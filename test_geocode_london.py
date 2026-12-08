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
