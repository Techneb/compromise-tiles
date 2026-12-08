"""permits/geocode_london.py's readers of an Idox licensing register: no network, invented rows."""
import sys
sys.path.insert(0, "permits")
import geocode_london as london

# A result's address block: the trading name, then the address on its last line. Floor words before the house number
# go, "London" before the postcode becomes a comma, and a result without a house number keeps its line.
PAGE = """
<li class="searchresult"><a href="/online-applications/licencingDetails.do?keyVal=K1">Pavement Licence Renewal</a>
  <p class="address"> <span>Example Bar</span> <br/> Basement And Ground Floor 12 Example Street London EC1A 1AA </p></li>
<li class="searchresult"><p class="address"> Caf&eacute; Sample <br/> Sample Yard London EC2B 2BB </p></li>
<li class="searchresult"><p class="address">  </p></li>
"""
assert london.idox_addresses([PAGE, PAGE[:PAGE.index("Caf")]]) == [
    ("", "12 Example Street, EC1A 1AA"), ("", "Sample Yard, EC2B 2BB"), ("", "12 Example Street, EC1A 1AA")]
print("ok (Idox addresses)")

# The search sends the whole form: a partial one is answered 500 by some registers. Hidden fields keep their values
# (the CSRF token), every other field goes empty, the chosen ones last; a button is never sent (Cancel would cancel).
FORM = """<form><input type="hidden" name="_csrf" value="t0k"/><input type="hidden" name="searchType" value="Licencing"/>
<input type="text" name="searchCriteria.reference" id="r"/><select name="searchCriteria.categoryType"><option/></select>
<input name="date(issuedStart)" type="text"/><input type="submit" name="cancel" value="Cancel"/></form>"""
assert london.search_form(FORM, {"searchCriteria.categoryType": "Pavement"}) == {
    "_csrf": "t0k", "searchType": "Licencing", "searchCriteria.reference": "", "searchCriteria.categoryType": "Pavement",
    "date(issuedStart)": ""}
print("ok (Idox search form)")

# Both Idox boroughs read through the same loader; every borough has a boundary to be held to.
import os
assert all(os.path.exists(f"boundaries/{slug}.geojson") for slug in london.BOROUGHS)
assert london.BOROUGHS["city-of-london"]["page"].startswith(london.CITY_IDOX) and london.BOROUGHS["city-of-london"]["points_only"]
print("ok (boroughs)")

# Hackney's sheet of applications: approved rows submitted within two years of the day (a licence runs two at most;
# the sheet has no expiry), the business name kept, the address its number, street and postcode.
import datetime
SHEET = """Date of submission,Business name,Street No.,Street name,City,Postcode,Consultation start date,Consultation end date,Consultation status,Licence status,Comments
12/06/26,Example Coffee,12,Example Street,London,N1 1AA,12/06/26,10/07/26,Closed,Approved,"Area 1: 1.0 m x 3.0 m"
01/02/2025,Sample Bar,3-5,Sample Road,London,E8 2BB,,,Closed,Approved,
01/02/25,Refused Cafe,7,Sample Road,London,E8 2BB,,,Closed,Declined,too narrow
01/12/24,Old Cafe,9,Old Road,London,E5 3CC,,,Closed,Approved,
05/11/26,Waiting Cafe,1,New Road,London,E9 4DD,,,Open,Pending,
"""
assert london.hackney(SHEET, datetime.date(2026, 12, 8)) == [
    ("Example Coffee", "12 Example Street, N1 1AA"), ("Sample Bar", "3-5 Sample Road, E8 2BB")]
assert london.hackney(SHEET, datetime.date(2028, 12, 8)) == []
print("ok (Hackney's sheet)")

# An NEC register's result table (Hammersmith and Fulham): the Details cell, a premises name then its address;
# the name before the house number goes, a row without a number keeps its line.
TABLE = """<table><tr><th>Reference No.</th><th>Licence Type</th><th>Details</th><th></th><th>Status</th></tr>
<tr><td><a href="/x?referenceNumber=LN%2F1">2022/1/PAVE</a></td><td>Pavement Licence</td>
 <td align="left">The Example Arms, 57 Example Road, London, W6 0AA</td><td></td><td>Current Licence</td></tr>
<tr><td><a href="/x">2023/2/PAVE</a></td><td>Pavement Licence</td><td>9 Sample Parade, London, SW6 1BB</td><td></td><td>Current Licence</td></tr>
<tr><td><a href="/x">2023/3/PAVE</a></td><td>Pavement Licence</td><td>Sample Wharf, London, W6 9ZZ</td><td></td><td>Current Licence</td></tr>
</table><span>Total Results: 3</span>"""
assert london.nec_addresses(TABLE) == [("", "57 Example Road, W6 0AA"), ("", "9 Sample Parade, SW6 1BB"), ("", "Sample Wharf, W6 9ZZ")]
print("ok (NEC addresses)")

# Islington's archive of consultations: one link a consultation, "start to end" beneath; those whose consultation
# ended within six months of the day (or is still open), each with its page's address.
ARCHIVE = """<ul>
<li><a href="/business/pavement-licence-consultations/example-cafe-consultation"><h2>Example Cafe Consultation</h2><p>01 December 2026 to 14 December 2026</p></a></li>
<li><a href="https://www.islington.gov.uk/business/pavement-licence-consultations/sample-bar"><h2>Sample Bar</h2> <p>02 July 2026 to 15 July 2026</p></a></li>
<li><a href="/business/pavement-licence-consultations/old-cafe"><h2>Old Cafe</h2><p>01 May 2026 to 14 May 2026</p></a></li>
<li><a href="/business/pavement-licence-consultations/undated"><h2>Undated</h2><p>soon</p></a></li>
</ul>"""
assert london.islington_links(ARCHIVE, datetime.date(2026, 12, 8)) == [
    "https://www.islington.gov.uk/business/pavement-licence-consultations/example-cafe-consultation",
    "https://www.islington.gov.uk/business/pavement-licence-consultations/sample-bar"]
ONE = "<dl><dt>Applicant name</dt><dd>Someone Ltd</dd><dt>Premises name</dt><dd>Example Cafe</dd><dt>Premises address</dt>" \
      "<dd>12 Example Street, London, N1 1AA</dd><dt>Start date</dt><dd>01 December 2026</dd></dl>"
assert london.islington_address(ONE) == ("", "12 Example Street, London, N1 1AA")
assert london.islington_address("<p>no address here</p>") is None
print("ok (Islington's consultations)")

# Lambeth's live consultations carry their own points and leave the page when the consultation ends, so the
# snapshot keeps what each read saw: a point is added once with the day it was seen, and dropped two years on.
LIVE = '<script id="consultations" type="application/json">[{"licenceType":"Pavement Licence","lat":51.4601234,"lng":-0.1401234,' \
       '"organisationName":"X"},{"licenceType":"Pavement Licence","lat":null,"lng":null},' \
       '{"licenceType":"Skip Licence","lat":51.47,"lng":-0.12}]</script>'
assert london.lambeth_points(LIVE) == [(51.460123, -0.140123)]
seen = lambda lat, lon, day: {"type": "Feature", "geometry": {"type": "Point", "coordinates": [lon, lat]},
                              "properties": {"kind": "TERRASSE", "placed": "register", "seen": day}}
kept = london.merge_seen([seen(51.46, -0.14, "2026-06-01"), seen(51.45, -0.11, "2024-11-30")],
                         [(51.46, -0.14), (51.47, -0.12)], datetime.date(2026, 12, 8))
assert kept == [seen(51.46, -0.14, "2026-06-01"), seen(51.47, -0.12, "2026-12-08")]
assert london.merge_seen(kept, [(51.46, -0.14), (51.47, -0.12)], datetime.date(2026, 12, 8)) == kept   # run twice: the same
print("ok (Lambeth's consultations)")
