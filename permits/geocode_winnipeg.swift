// Winnipeg's seasonal patios → permits/winnipeg.geojson, a hand-refreshed snapshot.
//
// The City of Winnipeg publishes its temporary seasonal patio registrations (data.winnipeg.ca, Socrata cd49-nk9h,
// "Seasonal Patios", Canada Open Government Licence) with a name and an address; since 2025 almost none carry a
// point. Like Houston's, the addresses are geocoded ONCE, here on a Mac, into a static GeoJSON the tile build reads
// whole through the `geojson` shape (with match="venues": the registrations are seasonal). Kept: the seasons that
// end in 2025 or later. Placed by Apple's geocoder (CLGeocoder), one request every 1.5 s; a row with a published
// point keeps it, a row the geocoder cannot place in Winnipeg is left out. Only the name is written.
//
//     swift permits/geocode_winnipeg.swift [permits/winnipeg.geojson]

import CoreLocation
import Foundation

let feed = "https://data.winnipeg.ca/resource/cd49-nk9h.json?$limit=5000"
let out = CommandLine.arguments.count > 1 ? CommandLine.arguments[1] : "permits/winnipeg.geojson"
let kept = ["2025 – October", "2026 – October", "2027 – October", "November 1, 2025", "November 1, 2026"]

struct Row: Decodable {
    let name: String?
    let address: String?
    let operational_dates: String?
    let location: Location?
    struct Location: Decodable { let coordinates: [Double]? }
}

func inWinnipeg(_ lat: Double, _ lon: Double) -> Bool { (49.71...50.02).contains(lat) && (-97.35 ... -96.95).contains(lon) }

let data = try Data(contentsOf: URL(string: feed.addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed)!)!)
let rows = try JSONDecoder().decode([Row].self, from: data)
    .filter { r in kept.contains { (r.operational_dates ?? "").contains($0) } }
let geocoder = CLGeocoder()
var features: [[String: Any]] = [], seen = Set<String>(), missed = 0

for r in rows {
    let name = (r.name ?? "").split(separator: " ").joined(separator: " ")
    guard !name.isEmpty, let address = r.address?.trimmingCharacters(in: .whitespaces), !address.isEmpty else { continue }
    var point: (Double, Double)?
    if let c = r.location?.coordinates, c.count == 2 { point = (c[1], c[0]) }
    if point == nil {
        let found = try? await geocoder.geocodeAddressString("\(address), Winnipeg, MB, Canada")
        if let c = found?.first?.location?.coordinate { point = (c.latitude, c.longitude) }
        try await Task.sleep(nanoseconds: 1_500_000_000)
    }
    guard let (lat, lon) = point, inWinnipeg(lat, lon) else { missed += 1; continue }
    let key = "\(name.lowercased())|\((lat * 1e4).rounded())|\((lon * 1e4).rounded())"
    guard seen.insert(key).inserted else { continue }
    features.append(["type": "Feature", "properties": ["name": name],
                     "geometry": ["type": "Point", "coordinates": [(lon * 1e6).rounded() / 1e6, (lat * 1e6).rounded() / 1e6]]])
}

let day = ISO8601DateFormatter.string(from: Date(), timeZone: .current, formatOptions: [.withFullDate])
let doc: [String: Any] = ["type": "FeatureCollection", "_source": [
    "feed": feed, "publisher": "City of Winnipeg", "licence": "Canada Open Government Licence",
    "geocoder": "Apple (CLGeocoder), where the feed has no point", "downloaded": day,
    "kept": "every seasonal patio of a season ending in 2025 or later that has a point or that the geocoder placed in Winnipeg"],
    "features": features]
try JSONSerialization.data(withJSONObject: doc, options: [.sortedKeys]).write(to: URL(fileURLWithPath: out))
print("\(features.count) patios written to \(out), \(missed) not placed")
