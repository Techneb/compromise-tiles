"""Esri's LERC2 (Limited Error Raster Compression, versions 3 and 4), one band of float32: what LINZ's elevation COGs
hold (TIFF compression 34887, no further deflate or zstd). A blob: a header, a validity mask (run-length coded, one
bit a pixel), then the pixels in 8 × 8 micro-blocks, each raw, a constant, or an offset plus bit-stuffed integers
times twice the maximum error. Read after Esri's reference decoder (github.com/Esri/lerc, src/LercLib/Lerc2.cpp,
BitStuffer2.cpp, BitMask.cpp, RLE.cpp); Huffman coding (bytes only) and the lossless float coding of version 6 are
refused."""
import array, struct
from builder.net import SourceError

FLOAT = 6        # LERC2's data type code of float32
REDUCED = {0: ("f", 4), 1: ("h", 2), 2: ("b", 1)}   # a float block's offset type by bits 6–7 of its first byte

def lerc2(blob, nodata=-9999.0):
    """One blob's pixels, row by row from the north, as array('f'); `nodata` where the mask says invalid."""
    head, at = header(blob)
    rows, cols = head["rows"], head["cols"]
    mask, at = validity(blob, at, rows * cols, head["valid"])
    out = array.array("f", [nodata]) * (rows * cols)
    if head["valid"] == 0: return out
    if head["zmin"] == head["zmax"]:
        return fill(out, mask, head["zmin"])
    if head["version"] >= 4:   # the band's own minimum and maximum (one band, so the header's again)
        at += 8
    if blob[at]:               # every valid pixel raw, in one sweep
        values = array.array("f", blob[at + 1:at + 1 + 4 * head["valid"]])
        k = 0
        for p in range(rows * cols):
            if mask is None or mask[p]: out[p], k = values[k], k + 1
        return out
    tiles(blob, at + 1, head, mask, out)
    return out

def header(blob):
    """The header's fields and where the mask starts."""
    if blob[:6] != b"Lerc2 ": raise SourceError("not a LERC2 blob")
    version, = struct.unpack_from("<i", blob, 6)
    if version not in (3, 4): raise SourceError(f"LERC2 version {version}")
    at = 14                    # past the version and the checksum
    if version >= 4:
        rows, cols, depth, valid, micro, size, kind = struct.unpack_from("<7i", blob, at)
        at += 28
    else:
        (rows, cols, valid, micro, size, kind), depth = struct.unpack_from("<6i", blob, at), 1
        at += 24
    error, zmin, zmax = struct.unpack_from("<3d", blob, at)
    if kind != FLOAT or depth != 1: raise SourceError(f"LERC2 type {kind}, depth {depth}: not one band of float32")
    return dict(version=version, rows=rows, cols=cols, valid=valid, micro=micro, error=error, zmin=zmin, zmax=zmax), at + 24

def validity(blob, at, count, valid):
    """The mask as bytes, 1 a valid pixel (None: all valid), and where it ends."""
    size, = struct.unpack_from("<i", blob, at)
    at += 4
    if size == 0: return (None if valid == count else bytes(count)), at
    bits = unrun(blob[at:at + size])
    return bytes((bits[p >> 3] >> (7 - (p & 7))) & 1 for p in range(count)), at + size

def unrun(raw):
    """Esri's run-length coding: a signed 16-bit count, then that many bytes as they are, or (a negative count) one byte
    repeated; -32768 ends."""
    out, at = bytearray(), 0
    while True:
        n, = struct.unpack_from("<h", raw, at)
        at += 2
        if n == -32768: return bytes(out)
        if n > 0: out += raw[at:at + n]; at += n
        else: out += raw[at:at + 1] * -n; at += 1

def fill(out, mask, value):
    for p in range(len(out)):
        if mask is None or mask[p]: out[p] = value
    return out

def tiles(blob, at, head, mask, out):
    """Every micro-block in order (block rows, then columns), decoded into `out`."""
    rows, cols, m = head["rows"], head["cols"], head["micro"]
    scale, zmax = 2 * head["error"], head["zmax"]
    for i0 in range(0, rows, m):
        for j0 in range(0, cols, m):
            pixels = [r * cols + c for r in range(i0, min(i0 + m, rows)) for c in range(j0, min(j0 + m, cols))]
            if mask is not None: pixels = [p for p in pixels if mask[p]]
            at = block(blob, at, j0, pixels, scale, zmax, out)

def block(blob, at, j0, pixels, scale, zmax, out):
    """One micro-block's valid pixels into `out`; where the next block starts."""
    flag = blob[at]
    at += 1
    if (flag >> 2) & 15 != (j0 >> 3) & 15: raise SourceError("LERC2 block out of step")
    kind = flag & 3
    if kind == 2:                                   # all zero
        for p in pixels: out[p] = 0.0
        return at
    if kind == 0:                                   # raw float32
        values = struct.unpack_from(f"<{len(pixels)}f", blob, at)
        for p, v in zip(pixels, values): out[p] = v
        return at + 4 * len(pixels)
    code, size = REDUCED.get(flag >> 6, (None, 0))
    if code is None: raise SourceError("LERC2 block offset type")
    offset, = struct.unpack_from("<" + code, blob, at)
    at += size
    if kind == 3:                                   # a constant
        for p in pixels: out[p] = offset
        return at
    integers, at = unstuff(blob, at)
    if len(integers) != len(pixels): raise SourceError("LERC2 block size")
    for p, n in zip(pixels, integers): out[p] = min(offset + n * scale, zmax)
    return at

def unstuff(blob, at):
    """BitStuffer2 (LERC2 version 3 on): a byte of bit count (bits 0–4), lookup flag (bit 5) and count width (bits 6–7),
    the count, then the integers packed from the least significant bit; with the lookup, the table's values (0 left
    out) and then each integer's index into it."""
    first = blob[at]
    width = (4, 2, 1)[first >> 6] if first >> 6 < 3 else None
    if width is None: raise SourceError("LERC2 bit-stuffing count width")
    bits, lookup = first & 31, first & 32
    count = int.from_bytes(blob[at + 1:at + 1 + width], "little")
    at += 1 + width
    if not lookup: return packed(blob, at, count, bits)
    entries = blob[at] - 1
    table, at = packed(blob, at + 1, entries, bits)
    indices, at = packed(blob, at, count, entries.bit_length())
    table = [0, *table]
    return [table[k] for k in indices], at

def packed(blob, at, count, bits):
    """`count` integers of `bits` bits each, least significant first, and where they end (whole bytes)."""
    size = (count * bits + 7) // 8
    if bits == 0: return [0] * count, at
    whole, mask = int.from_bytes(blob[at:at + size], "little"), (1 << bits) - 1
    return [(whole >> (k * bits)) & mask for k in range(count)], at + size
