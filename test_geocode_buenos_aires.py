"""permits/geocode_buenos_aires.py's choice of permits: no network, invented rows."""
import datetime
import sys
sys.path.insert(0, "permits")
import geocode_buenos_aires as ba


def row(state, ends, street="Calle Ejemplo", number="100"):
    return {"Estado vereda": state, "Fecha de Vencimiento": ends, "Dirección": street, "Altura": number}


# Kept: granted and not yet over, one per address (spaces folded); a refused, revoked, expired or undated permit, or an
# address without a house number, goes.
today = datetime.date(2026, 12, 21)
rows = [row("OTORGADO", "21/12/2026"), row("OTORGADO", "1/3/2027", "Calle  Ejemplo"), row("DENEGADO", "1/1/2030", number="5"),
        row("REVOCADO", "1/1/2030", number="6"), row("OTORGADO", "20/12/2026", number="7"), row("OTORGADO", "", number="8"),
        row("OTORGADO", "1/1/2030", number="s/n"), row(" OTORGADO ", "1/1/2030", "Avenida Muestra", "250")]
assert ba.kept(rows, today) == [("Calle Ejemplo", "100"), ("Avenida Muestra", "250")], ba.kept(rows, today)
print("ok (kept permits)")
