<p align="center">
  <img src="logo.png" width="112" height="112" alt="Compromise logo: a map pin with an approximately-equal sign">
</p>

<h1 align="center">compromise-tiles</h1>

<p align="center"><strong>Meet in the middle</strong><br>
The map data the Compromise app reads, cut into small JSON tiles.</p>

<p align="center"><a href="https://compromise.alephb.uk">Compromise website</a></p>

The tiles hold venues, terraces, building heights, streets and neighbourhoods, built from OpenStreetMap and from cities' own open data. This repository has the generator (`make_tiles.py` and its `builder/` package), the list of areas it builds (`cities.json`, with municipal boundaries in `boundaries/`), its tests, and a few tiles that have to be built off GitHub (`tiles/`).

## Tiles

Tiles are served from `https://tiles.alephb.uk/tiles/<layer>/<key>.json`, gzipped at rest, with `config.json` at the root. There are three cell sizes, each with its own key:

| Cell | Key | Layers |
|---|---|---|
| ~200 m | `int(lat*500),int(lon*500)` | `buildings-v2/`, `terraces-v2/`, `sources/`, `streets/`, `numbers/` |
| ~2 km (1/50°) | `int(lat*50),int(lon*50)` | `venues/` |
| ~4 km (1/25°) | `int(lat*25),int(lon*25)` | `streets-main/`, `places/`, `boundaries/`, `transit/` |

- `buildings-v2/`: building footprints with their heights.
- `terraces-v2/`: outdoor seating from city permits.
- `sources/`: which permit feed, building source and neighbourhood outlines each cell was built from, so the app can credit them.
- `venues/`: name, point, kind and outdoor seating of bars, cafés and restaurants, with optional OpenStreetMap details (and Overture Places' in some cities).
- `streets/`, `streets-main/` and `numbers/`: street lines, main roads only, and house-number ranges.
- `places/` and `boundaries/`: neighbourhood names, points and outlines.
- `transit/`: metro, tram, rail, bus and cable car lines with their stops (OpenStreetMap's routes, or a city's own GTFS feed where OpenStreetMap maps none or few).

The street, place and transit layers exist only for the areas marked `"streets": true` in `cities.json`. A cell with nothing in a layer has no file there. [FORMAT.md](FORMAT.md) describes the rows of each layer, and [BUILDINGS.md](BUILDINGS.md) the building footprints. [QUEUE.md](QUEUE.md) is the build queue.

## How the tiles are built

A GitHub Actions workflow rebuilds the tiles every Monday and uploads new and changed ones. OpenStreetMap comes from Geofabrik extracts, each downloaded once a day and kept cut to the areas it serves, and city and national feeds are downloaded in bulk. Before the build, a check asks each feed for a sample cell and opens an issue if a feed has died, shrunk sharply or changed its licence.

## Tests

The tests are plain Python scripts with asserts and need no network. `test_make_tiles.py` needs the packages in `requirements.txt`.

```sh
python3 -m pip install -r requirements.txt
for t in test_*.py; do python3 "$t" || echo "FAIL $t"; done
```

They run on every push and pull request, and again before every build.

## Crowd export

`https://tiles.alephb.uk/crowd/odbl/latest.csv.gz` lists facts about OpenStreetMap places that the app's users agreed on: the OSM element type and id, the fact, its value and the day it was agreed. A new file is built every week, with a dated copy beside it (`crowd/odbl/YYYY-MM-DD.csv.gz`). © Compromise contributors, available under the [Open Database License 1.0](https://opendatacommons.org/licenses/odbl/1-0/); its individual contents under the [Database Contents License 1.0](https://opendatacommons.org/licenses/dbcl/1-0/).

## Licences and credits

Each tile holds data from the sources below, depending on where it lies.
Licences are given as each publisher states them; where a publisher states
none, this says so rather than guessing.

**Everywhere**
- OpenStreetMap (venues and their outdoor seating; streets; place names; building footprints where no
  city or national source is used): © OpenStreetMap contributors, ODbL.
  Because these tiles include OpenStreetMap data, the tile set is
  published under the ODbL (share-alike).
- name-suggestion-index (chain names and cuisines of venues/): © name-suggestion-index contributors,
  BSD 3-Clause. Its notice is kept in `nsi_brands.json`.

**Transit lines (`transit/`) from a city's GTFS feed**
- Memphis: Memphis Area Transit Authority (MATA), GTFS feed (licence not stated by the publisher).
- Fresno: Fresno Area Express (FAX), City of Fresno, GTFS feed (licence not stated by the publisher).
- Virginia Beach: Hampton Roads Transit (HRT), GTFS feed (licence not stated by the publisher; Virginia DRPT's GTFS
  Feed Clearinghouse: provided as-is, the agencies retain full rights to the data).
- Oklahoma City: EMBARK (Central Oklahoma Transportation and Parking Authority), GTFS feed (EMBARK Terms of Use: a
  limited, revocable licence to use, reproduce, redistribute and display the data, provided as is). The feed also
  carries EMBARK Norman, Campus Area Rapid Transit (CART) and Citylink Edmond.
- Palermo: AMAT Palermo S.p.A., GTFS feed published by the Comune di Palermo on its open-data portal (CC BY 4.0).

**Venues in the cities with Overture Places**
- Overture Maps Foundation, Overture Places (kinds of bar, chains and closures of the venues): CDLA-Permissive 2.0.
  Its places draw on Meta, Microsoft, BrightQuery, Uberall, PinMeTo and OpenTravel (CDLA-Permissive 2.0),
  AllThePlaces (CC0 1.0) and Foursquare Open Source Places (© Foursquare Labs, Inc., Apache License 2.0,
  https://www.apache.org/licenses/LICENSE-2.0).

**Terrace permits and outdoor seats**
- Paris: Ville de Paris, ODbL.
- Toulouse: Mairie de Toulouse, Licence Ouverte 2.0.
- Strasbourg: Eurométropole de Strasbourg, Licence Ouverte 2.0.
- Anglet: Ville d'Anglet, Licence Ouverte 2.0.
- Rouen: Ville de Rouen, 2021 edition, Licence Ouverte 2.0.
- Lorient: Ville de Lorient, 2020 edition, Licence Ouverte 2.0.
- La Rochelle: Ville de La Rochelle (Licence ouverte / Open Licence).
- Issy-les-Moulineaux: Ville d'Issy-les-Moulineaux, 2020 list (licence not
  stated by the publisher).
- Boulogne-Billancourt: Ville de Boulogne-Billancourt, 2020 list (licence
  not stated by the publisher).
- Melbourne: City of Melbourne CLUE census, CC BY.
- Camden (London): Camden Council pavement licences, UK Open Government
  Licence v3. © Crown copyright and database rights 2026 OS AC0000849991.
- Amsterdam: Gemeente Amsterdam (licence not stated by the publisher).
- Vienna: City of Vienna open data (Schanigärten), CC BY 3.0 AT.
- Copenhagen: City of Copenhagen open data (Udeservering), CC BY 4.0.
- Madrid: Ayuntamiento de Madrid, censo de terrazas, CC BY 4.0.
- Barcelona: Ajuntament de Barcelona, Open Data BCN, CC BY 4.0.
- Seville: Gerencia de Urbanismo de Sevilla, veladores (licence not stated
  by the publisher).
- Basel: Kanton Basel-Stadt open data (Allmendbewilligungen), CC BY 4.0.
- Geneva: Ville de Genève, « Données SITG » (accès libre).
- Lisbon: Câmara Municipal de Lisboa, Quiosques e Bancas (food kiosks), CC0.
- Vilnius: © 2014 Vilniaus miesto savivaldybė; © 2014 SĮ 'Vilniaus Planas'
  (licence not stated by the publisher).
- Oslo: outdoor serving licences, Copyright Plan- og bygningsetaten i Oslo
  kommune (licence not stated by the publisher).
- Buenos Aires: Gobierno de la Ciudad de Buenos Aires, permisos de uso del
  espacio público, área gastronómica, CC BY 2.5 AR (2026-12-21 snapshot,
  geocoded with the city's USIG service).
- Adelaide: City of Adelaide, outdoor dining permits and property
  boundaries, CC BY (2026-09-28 snapshot; a few points from OpenStreetMap
  Nominatim, ODbL).
- Toronto: City of Toronto, CaféTO locations. Contains information
  licensed under the Open Government Licence – Toronto.
- Riga: Rīgas valstspilsētas pašvaldība, GEO RĪGA outdoor terraces
  (licence not stated by the publisher).
- Eindhoven: Gemeente Eindhoven, terras tekeningen (licence not stated by
  the publisher).
- San Sebastián: © Donostiako Udala - Ayuntamiento de Donostia / San
  Sebastián, Terrazas autorizadas (licence not stated by the publisher).
- New York: NYC Open Data (licence not stated by the publisher).
- Chicago: City of Chicago Data Portal. "The City of Chicago makes no
  claims as to the content, accuracy, timeliness, or completeness of any
  of the data provided at this site. The data provided at this site is
  subject to change at any time. It is understood that the data provided
  at this site is being used at one's own risk."
- San Francisco: DataSF, City and County of San Francisco, PDDL.
- Helsinki: Helsingin kaupunki, Kaupunkiympäristön toimiala, short-term land
  rentals (terrace areas), CC BY 4.0 through Helsinki Region Infoshare.
- Gothenburg: Göteborgs Stad, miljöförvaltningen, Restauranger med
  serveringstillstånd (outdoor serving), CC0 1.0.
- Stockholm: Stockholms stad, Trafikkontoret, Markupplåtelse (uteservering),
  CC0 1.0.
- Tartu: Tartu Linnavalitsus, hooajalised laiendused (välikohvikud), CC BY 4.0.
- Žilina: Mesto Žilina, terasy (licence not stated by the publisher).
- Nitra: Mesto Nitra, evidencia terás (licence not stated by the publisher).
- Washington DC: District Department of Transportation (DDOT), Annual Public
  Space Rental Permits, CC BY 4.0.
- Boston: City of Boston, Outdoor Dining (Public, 2024) (licence not stated by
  the publisher).
- Seattle: City of Seattle, Seattle Department of Transportation, Street Use
  Permits (licence not stated by the publisher).
- Kensington and Chelsea (London): Royal Borough of Kensington and Chelsea,
  Tables and Chairs licences (licence not stated by the publisher).
- Waltham Forest and Redbridge (London): © London Borough of Waltham Forest
  and © London Borough of Redbridge, pavement licences (2026-11-07
  snapshots, licence not stated by the publishers; geocoded with
  OpenStreetMap Nominatim, ODbL, and ONS postcode centres, OGL).
- Cambridge: © Cambridge City Council, pavement licences (2026-12-15
  snapshot, licence not stated by the publisher; geocoded with OpenStreetMap
  Nominatim, ODbL, and ONS postcode centres, OGL). Read by hand from the
  council's register: it changes only when refreshed by hand.
- Oxford: © Oxford City Council, pavement licences (2026-12-15 snapshot,
  licence not stated by the publisher; geocoded with OpenStreetMap Nominatim,
  ODbL, and ONS postcode centres, OGL). Read by hand from the council's
  register: it changes only when refreshed by hand.
- Southwark (London): © London Borough of Southwark, pavement licences
  (read from the council's public register at each build; licence not
  stated by the publisher).
- Tower Hamlets, Westminster, Merton and Richmond upon Thames (London):
  © London Borough of Tower Hamlets, © Westminster City Council, © London
  Borough of Merton and © London Borough of Richmond upon Thames, pavement
  licences (2026-11-07 snapshots, licence not stated by the publishers;
  geocoded with OpenStreetMap Nominatim, ODbL, and ONS postcode centres,
  OGL). Merton's and Richmond's were read by hand from their shared
  register, which a build cannot reach: they change only when refreshed
  by hand.
- Harrow (London): © London Borough of Harrow, pavement licences
  (2026-11-07 snapshot, licence not stated by the publisher; geocoded with
  OpenStreetMap Nominatim, ODbL, and ONS postcode centres, OGL). Read by
  hand from the council's register, which a build cannot reach: it
  changes only when refreshed by hand.
- Barnet (London): © London Borough of Barnet, pavement licences
  (2026-12-31 snapshot; geocoded with OpenStreetMap Nominatim, ODbL, and
  ONS postcode centres, OGL).
- City of London: © City of London Corporation, pavement licences
  (2026-12-08 snapshot, licence not stated by the publisher; geocoded with
  OpenStreetMap Nominatim, ODbL, and ONS postcode centres, OGL).
- Hackney (London): London Borough of Hackney, pavement licence
  applications approved in the two years to the 2026-12-08 snapshot (UK
  Open Government Licence v3.0; geocoded with OpenStreetMap Nominatim,
  ODbL, and ONS postcode centres, OGL).
- Hammersmith and Fulham (London): © London Borough of Hammersmith and
  Fulham, pavement licences (2026-12-08 snapshot, licence not stated by
  the publisher; geocoded with OpenStreetMap Nominatim, ODbL, and ONS
  postcode centres, OGL).
- Islington and Lambeth (London): © London Borough of Islington and
  © London Borough of Lambeth, pavement licence applications published
  for consultation (snapshots from 2026-12-08, licence not stated by the
  publishers; Islington's geocoded with OpenStreetMap Nominatim, ODbL, and
  ONS postcode centres, OGL).
- Edinburgh: © City of Edinburgh Council, tables and chairs permits
  (2026-10-05 snapshot, geocoded with OpenStreetMap Nominatim, ODbL, and
  ONS postcode centres, OGL).
- Los Angeles: City of Los Angeles, L.A. Al Fresco dining locations, 2021
  (licence not stated by the publisher).
- Thessaloníki: Δήμος Θεσσαλονίκης, shops of health interest (licence: the
  Ministry of the Interior's "Ανοιχτή Άδεια", as linked by the publisher),
  2017–2019.
- Hong Kong: Food and Environmental Hygiene Department, Restaurant
  Licences (licensed restaurants with outside seating accommodation),
  through the Common Spatial Data Infrastructure portal; DATA.GOV.HK Terms
  and Conditions ("You are allowed to browse, download, distribute, reproduce, hyperlink
  to, and print the Data for both commercial and non-commercial purposes
  on a free-of-charge basis", with the source identified).
- San Diego: City of San Diego, Development Permits (data.sandiego.gov),
  Open Data Commons Public Domain Dedication and License (PDDL).
- Tucson: City of Tucson, Patio Expansions (licence not stated by the
  publisher).
- Pittsburgh: City of Pittsburgh, Department of Mobility and Infrastructure,
  Outdoor Dining (licence not stated by the publisher).
- Málaga: Ayuntamiento de Málaga, Ocupación en vía pública de mesas y sillas
  (datosabiertos.malaga.eu), CC BY-SA 4.0 (the record also names CC BY 4.0;
  credited under the stricter).
- Philadelphia: City of Philadelphia, Department of Licenses and Inspections,
  Business Licenses (OpenDataPhilly), City of Philadelphia License.
- Calgary: The City of Calgary, Calgary Business Licenses (data.calgary.ca),
  under the City's Terms of Use.
- Long Beach: City of Long Beach, Parklets (licence not stated by the publisher;
  the City's Open Data terms of use).
- Detroit: City of Detroit, Right of Way Encroachments (licence not stated by the
  publisher).
- Québec: Ville de Québec, Permis délivrés à la Ville de Québec (Données
  Québec), Attribution (CC-BY 4.0).
- Baltimore: City of Baltimore (CitiStat), 2020 Minor Privilege accounts outdoor
  seating (licence not stated by the publisher).
- Orlando: City of Orlando, Use Permit Applications: Right of Way, Sidewalk Café
  (licence not stated by the publisher).
- Houston: City of Houston, Houston Health Department, Food Establishments with
  HDHHS Approved Dog Patios (Open Data Commons Attribution License); placed once
  with the US Census Bureau's geocoder (public domain).
- Winnipeg: City of Winnipeg, Seasonal Patios (data.winnipeg.ca), Canada Open
  Government Licence; placed once on the City of Winnipeg's Addresses
  (data.winnipeg.ca), Open Government Licence – Winnipeg, where the record has
  no point.
- Asheville: City of Asheville, Accela Permits (Outdoor Dining), Open Data
  Commons Public Domain Dedication and License (PDDL).
- Victoria: City of Victoria, Patio Area, City of Victoria Open Data Licence.
- Buffalo: City of Buffalo, Business Licenses (Sidewalk Cafe), Public Domain
  U.S. Government.
- St. Louis: City of St. Louis, Excise Division, Excise Establishments (Sidewalk
  Cafe Liquor and Summer Garden permits; licence not stated by the publisher);
  placed once with the US Census Bureau's geocoder (public domain).
- Providencia (Santiago): Municipalidad de Providencia, Terrazas en BNUP (licence not stated by
  the publisher).

**Municipal boundaries (`boundaries/`, a permit feed held to its own city)**
- Toronto: City of Toronto, Regional Municipal Boundary. Contains
  information licensed under the Open Government Licence – Toronto.
- Camden, Kensington and Chelsea, Waltham Forest, Redbridge, Southwark, Tower Hamlets, Westminster,
  Merton, Richmond upon Thames, Harrow, the City of London, Hackney, Hammersmith and Fulham, Islington and Lambeth (London): Office for National Statistics, Local Authority
  Districts (December 2025) Boundaries UK BFC. Source: Office for National
  Statistics licensed under the Open Government Licence v.3.0. Contains OS
  data © Crown copyright and database right 2025.
- Providencia (Santiago): Biblioteca del Congreso Nacional de Chile, Mapas vectoriales, Comunas
  ("Las personas o instituciones pueden usar libremente esta información, señalando como fuente a
  la Biblioteca del Congreso Nacional de Chile").

**Building footprints and heights**
- France: IGN BD TOPO, Licence Ouverte 2.0.
- Amsterdam, Rotterdam, The Hague, Utrecht, Amstelveen, Haarlem, Schiedam, Delft, Rijswijk, Groningen, Tilburg, Almere,
  Breda, Nijmegen, Arnhem, Maastricht, Leiden, 's-Hertogenbosch, Amersfoort, Leeuwarden, Alkmaar, Zwolle, Enschede, Dordrecht, Weert, Nederweert, Sneek,
  Diemen, Ouder-Amstel, Zaanstad, Landsmeer, Oostzaan, Haarlemmermeer, Waterland, Purmerend, Aalsmeer,
  Uithoorn, Heemstede, Bloemendaal, Zandvoort, Velsen, Beverwijk, Heemskerk, Wormerland, Edam-Volendam,
  Gooise Meren, Nieuwkoop: © 3DBAG by tudelft3d and 3DGI (https://docs.3dbag.nl/en/copyright/),
  CC BY 4.0.
- Berlin: Geoportal Berlin, Gebäudehöhen 2022, Datenlizenz Deutschland –
  Zero 2.0.
- Geneva, Vernier, Lancy, Meyrin, Carouge, Onex, Thônex, Le Grand-Saconnex, Chêne-Bougeries: « Données SITG »,
  Bâtiments hors-sol (accès libre).
- Bologna: Comune di Bologna, Carta Tecnica Comunale, CC BY 4.0.
- Turin: Regione Piemonte, BDTRE, CC BY 4.0.
- Wrocław: Gmina Wrocław, 2022 strategic noise map buildings (licence not
  stated by the publisher).
- Melbourne: City of Melbourne, 2023 Building Footprints, CC BY 4.0.
- Geelong: City of Greater Geelong, Roofprints (Geelong Data Exchange), CC BY 3.0
  AU; heights on OpenStreetMap's footprints.
- Yarra (Fitzroy, Collingwood, Richmond and the municipality's other suburbs): City of
  Yarra, 3D buildings by suburb (2015, CC BY 4.0), combined with OpenStreetMap's footprints.
- New York: NYC Open Data (licence not stated by the publisher).
- Chicago: City of Chicago Data Portal (disclaimer above).
- San Francisco: DataSF, PDDL.
- Tel Aviv: Tel Aviv-Yafo Municipality open data, "Structures" (free to
  share and adapt with credit).
- Jerusalem: Jerusalem Municipality, bldg2020 ("for reference and general
  use only", as stated by the publisher).
- Ramat Gan: Ramat Gan Municipality, buildings layer (licence not stated
  by the publisher).
- Be'er Sheva: Be'er Sheva Municipality, buildings (data.gov.il, licence
  "Other (Open)" as stated by the publisher).
- Holon: Holon Municipality, buildings layer (licence not stated by the
  publisher).
- Herzliya: Herzliya Municipality, buildings layer (licence not stated by
  the publisher).
- Netanya: Netanya Municipality, buildings layer (licence not stated by
  the publisher).
- Petah Tikva: Petah Tikva Municipality, buildings by floors (licence not
  stated by the publisher).
- Nicosia, Limassol, Larnaca, Paphos: Department of Lands and Surveys (Cyprus),
  Buildings (INSPIRE), CC BY 4.0.
- Hamburg: Freie und Hansestadt Hamburg, Landesbetrieb Geoinformation und
  Vermessung (LGV), 3D-Gebäudemodell LoD2-DE, Datenlizenz Deutschland –
  Namensnennung – 2.0.
- Denver: City and County of Denver, Building Outlines 2022 (licence not
  stated by the publisher).
- Cape Town: City of Cape Town, 2D Building Footprints (licence not stated
  by the publisher).
- Johannesburg: City of Johannesburg, Building Footprints (licence not
  stated by the publisher).
- San Sebastián: Gipuzkoa Provincial Council, INSPIRE Buildings ("may be
  reproduced, removed and reused freely on a nonexclusive basis, in whole
  or in part, by any person in any format and for any subsequent
  legitimate use"; "Authorship must be indicated in any case.").
- Bilbao: Diputación Foral de Bizkaia, cadastre, INSPIRE Buildings of
  Bizkaia, CC BY 4.0.
- São Paulo: Prefeitura de São Paulo, GeoSampa Edificações (licence not
  stated by the publisher).
- Calgary: City of Calgary, 3D Buildings. Contains information licensed
  under the Open Government Licence – City of Calgary.
- Vancouver: City of Vancouver, Building footprints 2009. Contains
  information licensed under the Open Government Licence – Vancouver.
- Zurich: Stadt Zürich, Blockmodell, CC0.
- Basel, Bern, Lucerne, Lugano, Winterthur, St. Gallen, Zug, Biel/Bienne, Fribourg, Neuchâtel, Derendingen: Federal Office of
  Topography swisstopo, swissBUILDINGS3D
  3.0 Beta (terms of use for free geodata and geoservices, OGD).
- Lausanne: Bundesamt für Statistik (BFS), Eidg. Gebäude- und Wohnungsregister (free use, source must be
  stated), with © OpenStreetMap contributors, ODbL.
- Austin: City of Austin, Building Footprints 2013 (licence not stated by
  the publisher).
- Los Angeles: City of Los Angeles, LARIAC4 Building Footprints (licence not
  stated by the publisher).
- Philadelphia: City of Philadelphia, L&I Building Footprints (the City
  reserves all rights; provided as is).
- Bratislava: Magistrát hlavného mesta SR, Bratislava,
  Pocet_obyvatelov_budovy (licence not stated by the publisher); heights
  on OpenStreetMap's footprints.
- Jakarta: Pemprov DKI Jakarta, Master Bangunan, Bangunan Jakarta (licence not
  stated by the publisher); floor counts on OpenStreetMap's footprints, only
  those OpenStreetMap does not give.
- Singapore: Contains information from the Housing & Development Board's HDB
  Property Information and HDB Existing Building (data.gov.sg), which is made
  available under the terms of the Singapore Open Data Licence version 1.0
  (https://data.gov.sg/open-data-licence); floor counts on OpenStreetMap's
  footprints, only those OpenStreetMap does not give.
- Gold Coast, Logan City, Brisbane, Cairns, Sunshine Coast: © State of Queensland (Department of Natural
  Resources and Mines, Manufacturing, and Regional and Rural Development),
  Building outlines [generated], CC BY 4.0.
- Vaughan, Toronto, Montréal, Markham, Hamilton, London (Ontario), Winnipeg, Québec, Halifax, Ottawa, Burnaby, Laval, Longueuil, Victoria, Kitchener, Regina, Saskatoon, Surrey, Kelowna,
  Dorval, Pointe-Claire, Dollard-des-Ormeaux, Kirkland, Beaconsfield, Sainte-Anne-de-Bellevue, Montréal-Est,
  Saint-Lambert, Brossard, Boucherville, Saint-Bruno-de-Montarville, Sainte-Julie, La Prairie, Candiac,
  Delson, Sainte-Catherine, Saint-Constant, Châteauguay, Repentigny, Terrebonne, Rosemère, Sainte-Thérèse,
  Boisbriand, Blainville, Saint-Eustache, Deux-Montagnes: Natural Resources Canada, Automatically
  Extracted Buildings. Contains information licensed under the Open
  Government Licence – Canada.
- Bogotá: Unidad Administrativa Especial de Catastro Distrital – UAECD
  (IDECA), Construcción, CC BY 4.0.
- Rio de Janeiro: Instituto Pereira Passos, Prefeitura da Cidade do Rio de
  Janeiro, Edificações (2013), CC BY 4.0.
- Edmonton: City of Edmonton, Rooflines (as of 2019). Contains information
  licensed under the Open Government Licence – City of Edmonton.
- London, Birmingham, Bristol, Leeds, Liverpool, Sheffield, Manchester,
  Bradford, Newcastle upon Tyne, Nottingham, Leicester, Kingston upon Hull,
  Reading, Preston, Coventry, Salford, Trafford, Gateshead, Sefton, Wirral, Brighton and
  Hove, Oxford, Cambridge,
  Bournemouth, Portsmouth, Southampton, Wakefield, York, Norwich, Derby, Plymouth, Milton Keynes, Exeter, Henley-on-Thames (South Oxfordshire): Environment
  Agency, LIDAR Composite DSM and DTM, 1 m. © Environment Agency copyright
  and/or database right 2022. All rights reserved. Open Government Licence;
  heights on OpenStreetMap's footprints.
- Washington DC: Office of the Chief Technology Officer (DC GIS), 2024 LiDAR –
  Normalized Digital Surface Model (CC0 1.0); heights on OpenStreetMap's footprints.
- Naples: Città Metropolitana di Napoli, SIT, LiDAR 2009 DSM and DTM (licence not
  stated by the publisher); heights on OpenStreetMap's footprints.
- Edinburgh, Glasgow: Scottish Government, Scottish Remote Sensing Portal, LiDAR for Scotland
  Phase V DSM and DTM. Contains public sector information licensed under the Open
  Government Licence v3.0; heights on OpenStreetMap's footprints.
- Cardiff, Swansea: Welsh Government and Natural Resources Wales, LiDAR DSM and
  DTM, 1 m (DataMapWales, LiDAR Data download). Contains public sector
  information licensed under the Open Government Licence v3.0; heights on
  OpenStreetMap's footprints.
- Albuquerque, Mesa, Minneapolis, Saint Paul, Lexington, Sacramento, Fresno,
  Milwaukee, San Juan: U.S. Geological Survey, 3D Elevation Program, lidar point
  clouds (public domain); heights on OpenStreetMap's footprints.
- Richmond, Madison, Tacoma, Providence, Spokane, Boulder, Ann Arbor, Santa
  Barbara: U.S. Geological Survey, 3D Elevation Program, lidar point clouds
  (public domain); heights on OpenStreetMap's footprints.
- Asheville, St. Petersburg, Charleston, Des Moines: U.S. Geological Survey, 3D
  Elevation Program, lidar point clouds (public domain); heights on
  OpenStreetMap's footprints.
- Salt Lake City, St. Louis, Buffalo, New Haven, Rochester (New York),
  El Paso: U.S. Geological Survey, 3D Elevation Program, lidar
  point clouds (public domain); heights on OpenStreetMap's footprints.
- Napoleon (Ohio), La Habra, Santa Ana, Tustin, North Tustin, Rosemead, Temple City,
  Alameda, West Hartford, Hartford: U.S. Geological Survey, 3D Elevation Program,
  lidar point clouds (public domain); heights on OpenStreetMap's footprints.
- Las Vegas, Honolulu: U.S. Geological Survey, 3D Elevation Program,
  lidar point clouds (public domain); heights on OpenStreetMap's footprints.
- Oakland: U.S. Geological Survey, 3D Elevation Program, lidar point clouds
  (public domain), and where they read none, City of Oakland, BuildingFootprints
  (licence not stated by the publisher); heights on OpenStreetMap's footprints.
- Athens (Georgia), Ithaca, Glenview, Winnetka, Calumet City: U.S. Geological Survey, 3D Elevation Program,
  lidar point clouds (public domain); heights on OpenStreetMap's footprints.
- Dublin: Laefer, D. F., Abuwarda, S., Vo, A.-V., Truong-Hong, L., Gharibi, H.,
  Aerial Laser and Photogrammetry Survey of Dublin City, 2015, New York
  University (CC BY 4.0); heights on OpenStreetMap's footprints.
- Canberra, Wollongong, Venice, Verona, Padua, Brescia, Modena, Pisa, Livorno, Trento, Cagliari, Vicenza, Torri di
  Quartesolo, Lonigo, Preganziol, Paese, Zero Branco, Carate Brianza, Inverigo,
  Gentofte, Copenhagen (where the city's layer gives none),
  Hvidovre, Rødovre, Tårnby, Gladsaxe, Herlev, Ballerup, Brøndby, Glostrup, Albertslund, Lyngby-Taarbæk,
  Dragør, Vallensbæk, Ishøj, Høje-Taastrup, Rudersdal, Furesø, Greve, Hørsholm, Port Phillip, Stonnington, Merri-bek, Darebin,
  Maribyrnong, Moonee Valley, Boroondara, Glen Eira, Bayside, Monash, Whitehorse, Hobsons Bay, Kingston (Victoria),
  Manningham, Banyule, Brimbank, Maroondah, Knox, Greater Dandenong, Frankston, Wyndham, Casey, Hume, Whittlesea,
  Melton, Mornington Peninsula, Cardinia, Nillumbik, Yarra Ranges (estimated heights):
  Overture Maps Foundation, overturemaps.org, Overture Maps buildings (ODbL, the buildings
  theme's licence as Overture states it); heights on OpenStreetMap's footprints, only those
  OpenStreetMap does not give. The heights come from Global ML Building Footprints, "Licensed
  by Microsoft under the Open Database License" (machine-learned estimates; Microsoft's own
  repository now states CDLA Permissive 2.0, credited here under the stricter ODbL), and,
  where Overture carries it, the USGS 3D Elevation Program (lidar; no licence stated by Overture,
  credited as if attribution were required).
- Kinshasa, Cairo, Giza, Kolkata, Mumbai, Bangalore, Delhi, Lima, Manila, Singapore,
  Ho Chi Minh City, Mexico City, San Luis Potosí, Puebla, Zapopan, Guadalajara,
  San Pedro Tlaquepaque, Tonalá, Ciudad Nezahualcóyotl, Naucalpan de Juárez, Santiago de Querétaro, Toluca, Mérida,
  Cancún, Xalapa de Enríquez, Mazatlán, Tijuana, Panama City, Guatemala City,
  Managua, Tegucigalpa, Santo Domingo (estimated heights): Google, Open Buildings 2.5D
  Temporal Dataset (2023 rasters), offered under "the Creative Commons Attribution (CC
  BY-4.0) license" or "the Open Data Commons Open Database License (ODbL) v1.0 license", the
  user's choice; used here under CC BY 4.0 (https://creativecommons.org/licenses/by/4.0/).
  "We have leveraged Copernicus Sentinel data (2016-2023) processed by the European Space
  Agency." W. Sirko et al., High-Resolution Building and Road Detection from Sentinel-2,
  arXiv:2310.11622 (2023). Machine-learned estimates; heights on OpenStreetMap's footprints,
  only those OpenStreetMap does not give.
- San Pedro Tlaquepaque, Tonalá, Ciudad Nezahualcóyotl, Naucalpan de Juárez, Santiago de
  Querétaro (building footprints where OpenStreetMap has none): Overture Maps Foundation,
  overturemaps.org, Overture Maps buildings (ODbL, the buildings theme's licence as Overture
  states it). The footprints come from Google, Open Buildings (offered under CC BY 4.0 or
  ODbL v1.0, credited here under both), and from Global ML Building Footprints, "Licensed by
  Microsoft under the Open Database License" (Microsoft's own repository now states CDLA
  Permissive 2.0, credited here under the stricter ODbL). Machine-learned outlines.
- Sydney, Parramatta, Blacktown, Cumberland, Fairfield, Canterbury-Bankstown, Strathfield, Burwood, Canada Bay,
  Inner West, Georges River, Bayside (New South Wales), Randwick, Sutherland Shire, Northern Beaches, Mosman, Willoughby,
  Lane Cove, Ryde, Ku-ring-gai, Hornsby, The Hills, Liverpool (New South Wales), Campbelltown, Camden, Penrith
  (estimated heights, and building footprints where OpenStreetMap has none): Overture Maps Foundation,
  Overture Maps buildings, with the credits given above for Canberra and San Pedro Tlaquepaque and the others.
- Córdoba (Argentina): Municipalidad de Córdoba, Catastro, Edificaciones (licence not stated by
  the publisher).
- Mendoza: Ciudad de Mendoza, Catastro público, Edificaciones (licence not stated by the publisher).
- Brasília: Secretaria de Desenvolvimento Urbano e Habitação do Distrito Federal (IDE-DF),
  Edificação (licence not stated by the publisher).
- Santiago, Valparaíso, Viña del Mar, Montevideo, Rosario, Medellín, Cali, Quito, Curitiba,
  Porto Alegre, Florianópolis, Belo Horizonte (estimated heights): Google, Open Buildings 2.5D
  Temporal Dataset, under CC BY 4.0, with the credits given above for Lima and the others.
  Valparaíso, Viña del Mar, Montevideo, Rosario, Medellín, Cali, Curitiba, Belo Horizonte
  (building footprints where OpenStreetMap has none): Overture Maps Foundation, Overture Maps
  buildings, with the credits given above for San Pedro Tlaquepaque and the others.
- Salvador, Fortaleza, Recife, Belém, Campinas, São Bernardo do Campo, Santo André, Niterói,
  Callao, Guayaquil, Santa Cruz de la Sierra, Arequipa, Asunción, Cochabamba, La Plata,
  Concepción (estimated heights): Google, Open Buildings 2.5D Temporal Dataset, under CC BY 4.0,
  with the credits given above for Lima and the others. Recife, Campinas, Callao, Guayaquil,
  La Plata (building footprints where OpenStreetMap has none): Overture Maps Foundation,
  Overture Maps buildings, with the credits given above for San Pedro Tlaquepaque and the others.
- São Gonçalo, Duque de Caxias, São João de Meriti, Nilópolis, Nova Iguaçu, Mesquita, Belford Roxo,
  Tlalnepantla de Baz, Ecatepec de Morelos, Huixquilucan, Atizapán de Zaragoza, Cuautitlán Izcalli,
  Cuautitlán, Coacalco de Berriozábal, Tultitlán, Chimalhuacán, Los Reyes La Paz, Chicoloapan, Ixtapaluca,
  Valle de Chalco Solidaridad, Chalco
  (estimated heights, and building footprints where OpenStreetMap has none): Google, Open Buildings 2.5D Temporal
  Dataset, under CC BY 4.0, with the credits given above for Lima and the others; Overture Maps Foundation, Overture
  Maps buildings, with the credits given above for San Pedro Tlaquepaque and the others.
- Graz, Linz, Salzburg, Innsbruck, Klagenfurt, Villach, Wels, Volders, Wattens, Tulfes,
  Klosterneuburg, St. Andrä-Wördern, Biedermannsdorf, Laxenburg, Achau, Münchendorf, Hornstein, Sierndorf, Göllersdorf, Hallwang, Kössen, Bregenz, Rankweil, Göfis, Feldkirch: Bundesamt für Eich- und Vermessungswesen (BEV), ALS-DOM and ALS-DGM
  Höhenraster 1 m (Stichtag 15.09.2025), CC BY 4.0; heights on OpenStreetMap's
  footprints.
- Auckland: Toitū Te Whenua Land Information New Zealand, Auckland Part 1 and
  Part 2 LiDAR 1m DSM and DEM (2024), licensors Regional Software Holdings
  Limited and Auckland Council, CC BY 4.0 (nz-elevation); heights on
  OpenStreetMap's footprints.
- Dunedin: Toitū Te Whenua Land Information New Zealand, Otago - Dunedin and
  Mosgiel LiDAR 1m DSM and DEM (2021) and Otago - Coastal Catchments LiDAR 1m
  DSM and DEM (2021), CC BY 4.0 (nz-elevation); heights on OpenStreetMap's
  footprints.
- Tauranga: Toitū Te Whenua Land Information New Zealand, Bay of Plenty -
  Tauranga LiDAR 1m DSM and DEM (2025), CC BY 4.0 (nz-elevation); heights on
  OpenStreetMap's footprints.
- Hamilton (New Zealand): Toitū Te Whenua Land Information New Zealand, Waikato -
  Hamilton LiDAR 1m DSM and DEM (2025), CC BY 4.0 (nz-elevation); heights on
  OpenStreetMap's footprints.
- Napier–Hastings: Toitū Te Whenua Land Information New Zealand, Hawke's Bay
  LiDAR 1m DSM and DEM (2023), CC BY 4.0 (nz-elevation); heights on
  OpenStreetMap's footprints.
- Antwerp, Ghent, Leuven, Mechelen, Ostend, Hasselt, Kortrijk, Bruges, Zaventem: Digitaal Vlaanderen, Digitaal Hoogtemodel Vlaanderen II, DSM
  and DTM, 1 m (Modellicentie voor gratis hergebruik; Bron: Digitaal Vlaanderen);
  heights on OpenStreetMap's footprints.
- Prague, Ostrava, Plzeň, Olomouc, České Budějovice, Liberec, Hradec Králové, Pardubice, Zlín, Karlovy Vary, Vyšší Brod: © ČÚZK, Digitální model povrchu České republiky 1. generace (DMP 1G) and
  Digitální model reliefu České republiky 5. generace (DMR 5G) (CC BY 4.0); heights
  on OpenStreetMap's footprints.
- Florence: Comune di Firenze, DSM Lidar 2023 and DTM Lidar 2023, CC BY 4.0;
  heights on OpenStreetMap's footprints.
- Belfast: Department for Infrastructure (Rivers), Belfast City LIDAR 2006 (DSM
  and DTM, 0.5 m), OpenDataNI. "Belfast City LIDAR is provided by the Department
  for Infrastructure (Rivers) with the permission of the copyright owner, Cyient
  Europe Limited, and licensed under the Open Government Licence v3.0"; heights
  on OpenStreetMap's footprints.
- Tokyo, Osaka: 3D City Model (Project PLATEAU), Tokyo 23 wards and Osaka
  City, 2025 editions, Ministry of Land, Infrastructure, Transport and
  Tourism (MLIT), processed into footprints and heights. Public Data
  License 1.0 (compatible with CC BY 4.0). 「3D都市モデル（Project
  PLATEAU）東京都23区・大阪市（2025年度）」（国土交通省）を加工して作成。
- Yokohama, Kawasaki, Saitama, Nagoya, Kyoto, Hiroshima, Fukuoka, Kitakyushu,
  Sendai, Sapporo: 3D City Model (Project PLATEAU), each city's latest edition
  (2020 to 2025), Ministry of Land, Infrastructure, Transport and Tourism
  (MLIT), processed into footprints and heights. Public Data License 1.0
  (compatible with CC BY 4.0). 「3D都市モデル（Project PLATEAU）横浜市（2024年度）・
  川崎市（2022年度）・さいたま市（2025年度）・名古屋市（2022年度）・京都市（2025年度）・
  広島市（2024年度）・福岡市（2024年度）・北九州市（2020年度）・仙台市（2024年度）・
  札幌市（2020年度）」（国土交通省）を加工して作成。
- Chiba, Sagamihara, Shizuoka, Hamamatsu, Niigata, Kanazawa, Okayama, Matsuyama,
  Utsunomiya, Naha: 3D City Model (Project PLATEAU), each city's latest
  edition (2020 to 2025), Ministry of Land, Infrastructure, Transport and Tourism
  (MLIT), processed into footprints and heights. Public Data License 1.0
  (compatible with CC BY 4.0). 「3D都市モデル（Project PLATEAU）千葉市（2024年度）・
  相模原市（2024年度）・静岡市（2023年度）・浜松市（2023年度）・新潟市（2023年度）・
  金沢市（2024年度）・岡山市（2025年度）・松山市（2020年度）・
  宇都宮市（2023年度）・那覇市（2020年度）」（国土交通省）を加工して作成。
- Kobe: Hyogo Prefecture, 兵庫県_全域DSM and 兵庫県_全域DEM (2010–2018), through
  G空間情報センター, CC BY 4.0; heights on OpenStreetMap's footprints.
- Buenos Aires: Gobierno de la Ciudad de Buenos Aires, Tejido Urbano
  (Subsecretaría de Planeamiento), CC BY 2.5 AR.
- Milan: Comune di Milano, Database Topografico (DBT) 2020, CC BY 4.0.
- Rome: Regione Lazio, Database Geotopografico (DBGT) 2020, Roma. Fonte:
  Regione Lazio.
- Palermo: Comune di Palermo, Carta Tecnica Comunale – Unità volumetriche,
  CC BY 4.0.
- Mississauga: City of Mississauga, 3D Massing Model (LOD2), used under the
  City of Mississauga Terms of Use:
  https://mississauga.maps.arcgis.com/sharing/rest/content/items/961c790805c14d8da258ec91bf4117e3/data
- Düsseldorf, Essen, Dortmund, Wuppertal, Duisburg, Bochum, Bielefeld, Bonn, Cologne, Münster, Aachen, Gelsenkirchen,
  Oberhausen, Mönchengladbach, Krefeld, Hagen, Mülheim an der Ruhr: Geobasis
  NRW, 3D-Gebäudemodell LoD2 (Datenlizenz Deutschland –
  Zero – Version 2.0).
- Nuremberg, Augsburg, Munich, Regensburg, Würzburg, Erlangen, Schwabhausen, Jettingen-Scheppach, Langdorf: Datenquelle: Bayerische Vermessungsverwaltung –
  www.geodaten.bayern.de, 3D-Gebäudemodelle LoD2 (CC BY 4.0).
- Leipzig, Dresden, Chemnitz, Tharandt: GeoSN, 3D-Gebäudemodell LoD2 (Datenlizenz Deutschland –
  Namensnennung – Version 2.0).
- Mannheim, Stuttgart, Freiburg, Heidelberg, Karlsruhe, Ulm, Konstanz, Heilbronn, Wangen im Allgäu, Eriskirch, Oberkochen, Murrhardt: LGL Baden-Württemberg, 3D-Gebäudemodell LoD2
  (Datenlizenz Deutschland – Namensnennung – Version 2.0).
- Mainz, Koblenz, Preist, Eisenach (Eifel), Ralingen, Gimbweiler: ©GeoBasis-DE / LVermGeoRP 2026, dl-de/by-2-0, www.lvermgeo.rlp.de, 3D-Gebäudemodell LoD2 [Daten bearbeitet].
- Kiel, Lübeck, Barsbüttel, Schwentinental: Landesamt für Vermessung und Geoinformation Schleswig-Holstein (LVermGeo SH), 3D-Gebäudemodell
  LOD2, CC BY 4.0 (http://creativecommons.org/licenses/by/4.0), data changed (processed into footprints and heights).
- Rostock: © GeoBasis-DE/M-V 2026, 3D-Gebäudedaten LoD2 (CC BY 4.0).
- Halle (Saale), Magdeburg: © GeoBasis-DE / LVermGeo ST 2026, dl-de/by-2-0, 3D-Gebäudemodell LoD2 [Daten bearbeitet].
- Potsdam: GeoBasis-DE / LGB 2026, 3D-Gebäudemodell LoD2 (Datenlizenz Deutschland – Namensnennung – Version 2.0),
  data changed (processed into footprints and heights).
- Saarbrücken, Nohfelden: © GeoBasis DE/LVGL-SL 2026, dl-de/by-2-0, www.lvgl.saarland.de, Gebäude 3D LoD2 [Daten bearbeitet].
- Frankfurt, Offenbach am Main, Wiesbaden, Kassel, Darmstadt, Siegbach: Hessische Verwaltung für Bodenmanagement und Geoinformation
  (HVBG), 3D-Gebäudemodelle LoD2, bearbeitet (processed into footprints and
  heights). HVBG's terms allow any use without restriction or condition;
  credited as Datenlizenz Deutschland – Namensnennung – Version 2.0 asks.
- Copenhagen: Københavns Kommune, bygninger (licence not stated by the publisher).
- Bremen: Landesamt GeoInformation Bremen, 3D-Gebäudemodell LoD2 (CC BY 4.0).
- Detroit: Southeast Michigan Council of Governments (SEMCOG), Buildings 2024
  (SEMCOG Copyright License Agreement). © SEMCOG.
- Columbus: City of Columbus, Building Footprints (licence not stated by the publisher).
- Anaheim: City of Anaheim, Building Footprint (CC BY 4.0, as quoted by the publisher).
- Cincinnati: CAGIS, Hamilton County Building Footprints (licence not stated by the
  publisher).
- Nashville: Metropolitan Government of Nashville and Davidson County, Building
  Footprints (licence not stated by the publisher).
- Louisville: LOJIC (Louisville/Jefferson County Information Consortium), Jefferson
  County KY Buildings with Building Heights (licence not stated by the publisher).
- Phoenix: NGA and USGS, LiDAR-Derived 3D Building Footprints, metro-Phoenix (2014),
  through Arizona State University's GeoHub (licence not stated by the publisher).
- Omaha: DCGIS (Douglas County), 2022 Building Footprints (licence not stated by the
  publisher).
- Memphis: City of Memphis, Building Footprints (licence not stated by the publisher).
- Riverside: City of Riverside, Downtown Buildings (licence not stated by the publisher).
- Vienna: City of Vienna, Flächen-Mehrzweckkarte Baukörpermodell (data.wien.gv.at, CC BY 4.0).
- Hong Kong: Lands Department, Building, through the Common Spatial Data Infrastructure
  portal (CSDI Portal Terms and Conditions: free reuse with the source identified).
- Houston, Orlando, San Antonio, Dallas, Jacksonville, Fort Worth, Charlotte,
  Indianapolis, Oklahoma City, Atlanta, Raleigh, Kansas City, Miami, Tampa,
  Tulsa, Cleveland, New Orleans, Aurora, Colorado Springs, Decatur, Miami Beach,
  Coral Gables, Boise, Santa Fe,
  Cicero, Berwyn, Riverside (Illinois), River Forest, Skokie, Maywood, Franklin Park, Des Plaines, Burbank
  (Illinois), La Grange, Oak Lawn, Calumet Park, Elmhurst: Oak Ridge National
  Laboratory (ORNL) and FEMA Geospatial Response
  Office, USA Structures (CC BY 4.0), combined with OpenStreetMap's footprints.
- San Salvador: Ministerio de Turismo (MITUR), Altura de las edificaciones, made by
  Asociación Temporal Suma Cotrans City Plan ("Propiedad absoluta del Ministerio de
  Turismo"; no licence stated, credited to the publisher), the historic centre only.
- Brussels and the Region's 18 other communes: paradigm.brussels, UrbIS-Buildings3D (CC0).
- Seattle: City of Seattle, Building Outlines 2015 (licence not stated by the publisher),
  with the U.S. Geological Survey's 3D Elevation Program (public domain), combined with
  OpenStreetMap's footprints.
- Virginia Beach: City of Virginia Beach, Center for GIS, Building Footprints (© City of
  Virginia Beach; licence not stated by the publisher), with the U.S. Geological Survey's 3D
  Elevation Program (public domain).
- Portland: City of Portland, Bureau of Planning and Sustainability, Building Footprints
  (licence not stated by the publisher).
- Hannover, Braunschweig, Göttingen, Osnabrück, Oldenburg, Wolfsburg: LGLN, 3D-Gebäudemodell LoD2 (Datenlizenz Deutschland – Namensnennung
  – Version 2.0).
- Brno: Statutární město Brno (data.brno.cz), Výška budov (CC BY).
- Lublin, Bydgoszcz, Gdańsk, Szczecin, Warsaw, Kraków, Łódź, Poznań, Radom, Białystok, Katowice, Gdynia,
  Częstochowa, Kołobrzeg, Kielce, Rzeszów, Gorzów Wielkopolski, Sopot, Gliwice: Główny Urząd Geodezji i Kartografii (GUGiK), Modele 3D budynków LoD1 (CC BY 4.0).
- Riga: Valsts zemes dienests (State Land Service of Latvia), cadastre buildings,
  through GEO RĪGA (licence not stated by the publisher).
- Espoo: City of Espoo, Espoon rakennukset (Helsinki Region Infoshare, CC BY 4.0).
- Tallinn: Maa- ja Ruumiamet, Eesti 3D hoonete LoD1 (CC BY 4.0).
- Tartu, Pärnu: Eesti topograafia andmekogu: Maa- ja Ruumiamet, ETAK buildings (CC BY 4.0).
- Tampere: Tampereen kaupunki, rakennusten osat (CC BY 4.0).
- Turku: Turun kaupunki, Rakennukset (licence not stated by the publisher).
- Aarhus: Aarhus Kommune, geokodede BBR-bygninger (Open Data DK, CC BY 4.0).
- Bergen, Trondheim: Kartverket, Nasjonal høydemodell (CC BY 4.0), with © OpenStreetMap
  contributors, ODbL.
- Christchurch: Christchurch City Council, Building (CC BY 4.0).
- Wellington: Wellington City Council, Building Footprints (CC BY 4.0).
- Catania, Bagheria, Carini, Misilmeri, Villabate, Ficarazzi, Capaci, Belmonte Mezzagno,
  Altofonte, Isola delle Femmine, Torretta, San Pietro Clarenza, Alessandria della Rocca: Regione Siciliana - SITR, Carta Tecnica 1:2000
  DBTRS (CC BY 4.0, the geoportal's terms).
- Zagreb: Grad Zagreb, ZG3D 2022 3D model Grada Zagreba (Otvorena dozvola).
- Ljubljana, Maribor: Geodetska uprava Republike Slovenije, Ciklično lasersko skeniranje Slovenije
  2023–2025, nDMP (CC BY 4.0); heights on OpenStreetMap's footprints.
- Liège, Namur, Mons, Tubize: Service public de Wallonie (SPW), Bâtiments 3D 2013-2014 (CC BY 4.0); heights on
  OpenStreetMap's footprints.
- Luxembourg, Esch-sur-Alzette: Administration du Cadastre et de la Topographie, Bâtiments 3D 2023 (CC0).
- Belgrade: Beoland, Beograd 3D (licence not stated by the publisher).
- San José: Municipalidad de San José, SIG_SER_3D_Edificaciones ("Definidos
  por la Municipalidad de San José").
- San Jose, Cupertino, Sunnyvale, Mountain View: County of Santa Clara; Sanborn Map Co., Buildings Footprints 2D
  (licence not stated by the publisher).
- Genoa: Regione Liguria, DB Geotopografico NC5 3D (CC BY 4.0).
- Trieste, Udine: Regione Autonoma Friuli Venezia Giulia, CTRN 1:5000, Edificato (2nd edition),
  CC BY 4.0.
- Bergamo: Comune di Bergamo, Database Topografico, IODL 2.0.
- Parma: Comune di Parma, Livello cartografico dei fabbricati e manufatti 2025, Creative
  Commons Attribution.
- Reggio Emilia: Comune di Reggio Emilia, Edifici del territorio (uso prevalente), CC BY 4.0.
- Prato: Comune di Prato, Edifici, CC BY-SA.
- Bolzano: Provincia autonoma di Bolzano - Alto Adige, Modello digitale della superficie (DSM)
  0,5 m and Modello digitale del terreno (DTM) 0,5 m, CC0; heights on OpenStreetMap's footprints.
- Lisbon, Almada, Oeiras, Braga, Coimbra, Faro,
  Amadora, Odivelas, Loures, Cascais, Sintra, Seixal, Barreiro, Moita, Montijo, Vila Franca de Xira, Alcochete:
  Direção-Geral do Território, LiDAR Modelos Digitais de Superfície and do
  Terreno 50 cm (CC BY 4.0); heights on OpenStreetMap's footprints.
- Sofia: Sofiaplan, Сгради 18.12.2009 (licence not stated by the publisher).
- Spain (Madrid, Seville, Barcelona, Valencia, Zaragoza, Málaga, Palma,
  Las Palmas, Murcia, Alicante, Córdoba, Valladolid, Vigo, Gijón, L'Hospitalet de
  Llobregat, Badalona, Getafe, Alcobendas, Santa Coloma de Gramenet, Cornellà de
  Llobregat, Esplugues de Llobregat, Sant Adrià de Besòs, Sant Boi de Llobregat, El Prat
  de Llobregat, Viladecans, Castelldefels, Gavà, Sant Feliu de Llobregat, Sant Joan Despí,
  Sant Just Desvern, Molins de Rei, Sant Cugat del Vallès, Cerdanyola del Vallès, Ripollet,
  Montcada i Reixac, Sabadell, Terrassa, Mataró, Utebo, Cuarte de Huerva, La Puebla
  de Alfindén, Cadrete, María de Huerva, Villanueva de Gállego, Zuera, Alagón, La Muela, Tauste, Granada,
  A Coruña, Santiago de Compostela, Santander, Oviedo, Salamanca, Burgos, Cádiz, Tarragona, Santa Cruz de Tenerife,
  León, Almería, Jerez de la Frontera, Girona, Castellón de la Plana, Cartagena, Elche,
  Albacete, Lleida, Alcalá de Henares, Lugo, Torrevieja, Marbella, Jaén, Logroño, Torrelles de Llobregat, Pozuelo de Alarcón):
  outlines and heights derived from the Dirección General del Catastro's
  INSPIRE Buildings service (INSPIRE access and use licence). A derived
  dataset, not cadastral information; the cadastre's own files are not
  redistributed.

**Area boundaries (`boundaries/`)**
- Greater London: Office for National Statistics, Regions (December 2024)
  Boundaries EN BFE, Open Government Licence v3.0. Contains OS data ©
  Crown copyright and database right 2024.
- Birmingham, Bristol, Leeds, Liverpool (`liverpool-ons.geojson`, the lidar
  row's; `liverpool.geojson`, the tiled area's, stays OpenStreetMap's, ODbL),
  Sheffield, and for their lidar rows Manchester (`manchester-ons.geojson`),
  Bradford, Newcastle upon Tyne (`newcastle-upon-tyne-ons.geojson`),
  Nottingham, Leicester, Kingston upon Hull, Reading, Preston, Coventry,
  Glasgow (`glasgow-ons.geojson`), Cardiff (`cardiff-ons.geojson`) and Swansea
  (`swansea-ons.geojson`); the tiled areas' outlines of the same
  names stay OpenStreetMap's, ODbL. Since 2026-12-08 the tiled areas of
  Bradford, Nottingham, Leicester, Kingston upon Hull
  (`kingston-upon-hull-whole.geojson`, with the old core's cells), Reading,
  Preston, Coventry, Cardiff and Swansea (`swansea-whole.geojson`, likewise)
  are these districts too: Office for National Statistics, Local Authority Districts
  (December 2025) Boundaries UK BFC, Open Government Licence v3.0. Contains
  OS data © Crown copyright and database right 2025.
- Cicero, Berwyn, Riverside (Illinois), River Forest, Glenview, Skokie, Winnetka, Maywood, Franklin Park, Des
  Plaines, Burbank (Illinois), La Grange, Oak Lawn, Calumet Park, Elmhurst, Calumet City (each the township
  or city; Des Plaines's with Norwood Park's part past Chicago): U.S. Census Bureau, TIGER/Line county subdivisions
  (TIGERweb), public domain.
- Sunnyvale, Mountain View, Elizabeth (each the city), Garden City (the village), Plainview (the
  census-designated place): U.S. Census Bureau, TIGER/Line places (TIGERweb), public domain.
- Virginia Beach (`virginia-beach.geojson`, the city less its water of 1 km²
  or more, with the old core's cells): U.S. Census Bureau, TIGER/Line places
  and areal hydrography (TIGERweb), public domain.
- Graz, for its buildings row (`graz-statistik.geojson`; the tiled area's outline
  `graz.geojson` stays OpenStreetMap's, ODbL): Statistik Austria, Gliederung
  Österreichs in Gemeinden 2026-01-01, CC BY 4.0.
- Frankfurt's heights row (`frankfurt-stadt.geojson`, the union of its
  Stadtteile; `frankfurt.geojson`, the tiled area's, stays OpenStreetMap's,
  ODbL): quelle: Stadt Frankfurt am Main, www.frankfurt.de, Stadtteile (WFS
  Stadtgebietsgliederung), Datenlizenz Deutschland – Namensnennung – Version 2.0.
- Florence's heights row (`florence-comune.geojson`, the union of its aree
  elementari; `florence.geojson`, the tiled area's, stays OpenStreetMap's,
  ODbL): Comune di Firenze, aree elementari 2021, Creative Commons Attribuzione
  4.0 Internazionale (CC-BY 4.0).
- Brussels's heights row (`brussels-region.geojson`, the Brussels-Capital Region; the
  tiled area's `brussels.geojson` stays the City's): paradigm.brussels, UrbIS, Municipalities,
  CC0, merged with the City's outline.
- Madrid, Valencia, Las Palmas and Vigo, for their Catastro rows since
  2026-12-08 (the tiled areas' own outlines, `madrid.geojson`,
  `valencia.geojson`, `las-palmas.geojson`, `vigo.geojson`): © OpenStreetMap
  contributors, ODbL (each municipality's administrative boundary).

**Communes (France: their names and codes in `coverage.json`)**
- Etalab geo API, Licence Ouverte 2.0; IGN Admin Express through apicarto
  (Licence Ouverte 2.0) when the geo API does not answer.

**City boundaries (`boundaries/`)**
- Liège, Namur, Mons, Tubize: SPF Finances - AGDP, Limites administratives wallonnes (through the SPW), CC BY 4.0.
- Luxembourg, Esch-sur-Alzette: Administration du Cadastre et de la Topographie, Limites administratives, CC0.
- Ljubljana, Maribor: Geodetska uprava Republike Slovenije, Register prostorskih enot, občine (CC BY 4.0).
- Poitiers, Dunkerque, Quimper, Saint-Nazaire, Chambéry, Vannes, Valenciennes, Saint-Denis (La Réunion), Saint-Pierre (La Réunion), Chalon-sur-Saône, Belfort, Narbonne, Meaux, Castres, Torcy, Sélestat, Le Pecq, Montesson, Figeac, Grenade, Jouy-en-Josas, Castelnau-d'Estrétefonds, Nègrepelisse, Saint-Mathieu-de-Tréviers, Bièvres, Les Molières, Dieupentale, Giroussens, Triguères, Kogenheim, Berry-Bouy, Técou, Castelnau-de-Montmiral, Bruch, Montalzat, Montaut, Bolsenheim, Anzême, Cronat, Rouvroy, Saint-Michel-de-Volangis, Brunoy, Gaillac, Lisle-sur-Tarn, Noé, Graulhet, Morcourt, Bouloc,
  Bellevigne-en-Layon, Vibraye, Saint-Germain-de-la-Grange, Thiverval-Grignon, Plaisir, Lugny-Champagne, Sancergues, Verneuil, Champvert, Guern, Bosmoreau-les-Mines: Etalab geo API (IGN Admin Express), Licence Ouverte 2.0.
- 's-Hertogenbosch, Amersfoort, Leeuwarden, Alkmaar, Zwolle, Enschede, Dordrecht, Weert, Nederweert, Sneek (Súdwest-Fryslân), Nieuwkoop: CBS, Wijken en buurten 2025 (gemeenten, through PDOK), CC BY 4.0.
- Selkirk (the settlement): National Records of Scotland, Settlement Boundaries, © Crown copyright and database right,
  Open Government Licence v3.0.
- Leuven, Mechelen, Ostend, Hasselt, Kortrijk, Bruges, Zaventem: Digitaal Vlaanderen, Voorlopig referentiebestand gemeentegrenzen (VRBG),
  Modellicentie Gratis Hergebruik.
- A Coruña, Santiago de Compostela, Santander, Oviedo, Salamanca, Burgos, Cádiz, Tarragona, Santa Cruz de Tenerife,
  León, Almería, Jerez de la Frontera, Girona, Castellón de la Plana, Cartagena, Elche,
  Albacete, Lleida, Alcalá de Henares, Lugo, Torrevieja, Marbella, Jaén, Logroño, Torrelles de Llobregat, Pozuelo de Alarcón: Instituto Geográfico Nacional,
  Unidades administrativas (INSPIRE), CC BY 4.0.
- Ostrava, Plzeň, Olomouc, České Budějovice, Liberec, Hradec Králové, Pardubice, Zlín, Karlovy Vary, Vyšší Brod: © ČÚZK, RÚIAN, obce
  (CC BY 4.0).
- Kołobrzeg, Kielce, Rzeszów, Gorzów Wielkopolski, Sopot, Gliwice: Główny Urząd Geodezji i Kartografii (GUGiK),
  Państwowy Rejestr Granic (Sopot less Gdańsk's and Gdynia's tiled areas).
- Linz, Salzburg, Innsbruck, Klagenfurt, Villach, Wels,
  Klosterneuburg, St. Andrä-Wördern, Biedermannsdorf, Laxenburg, Achau, Münchendorf, Hornstein, Sierndorf, Göllersdorf, Hallwang, Kössen, Bregenz, Rankweil, Göfis, Feldkirch: Statistik Austria, Gliederung Österreichs in Gemeinden
  2026-01-01, CC BY 4.0.
- Venice, Verona, Padua, Trieste, Bergamo, Brescia, Parma, Modena, Reggio Emilia, Pisa, Prato,
  Livorno, Trento, Bolzano, Cagliari, Udine: ISTAT, Confini delle unità amministrative a fini
  statistici al 1° gennaio 2025, CC BY 4.0.
- Granada: Instituto de Estadística y Cartografía de Andalucía, Datos Espaciales de
  Referencia de Andalucía (DERA), términos municipales, CC BY 4.0.
- Bern, Lausanne, Lucerne, Lugano, Winterthur, St. Gallen, Zug, Biel/Bienne, Fribourg, Neuchâtel, Derendingen: Federal Office of
  Topography swisstopo, swissBOUNDARIES3D (terms of use for free geodata and geoservices, OGD).
- Yokohama, Kawasaki, Saitama, Nagoya, Kyoto, Kobe, Hiroshima, Fukuoka, Kitakyushu,
  Sendai, Sapporo, Chiba, Sagamihara, Shizuoka, Hamamatsu, Niigata, Kanazawa, Okayama,
  Matsuyama, Utsunomiya, Naha: 出典：政府統計の総合窓口(e-Stat)（https://www.e-stat.go.jp/）, 2020
  census small areas, their water areas left out, dissolved into each city (e-Stat
  terms of use, compatible with CC BY 4.0).
- Shizuoka, Hamamatsu (each its built-up area): 出典：政府統計の総合窓口(e-Stat)
  （https://www.e-stat.go.jp/）, 2020 census Densely Inhabited Districts (人口集中地区)
  and the busier streets around them, held to the city (e-Stat terms of use,
  compatible with CC BY 4.0).
- Paris (the city, `paris.geojson`): Ville de Paris, Arrondissements,
  Open Database License (ODbL); its 20 arrondissements dissolved into one.
- Rouen: Métropole Rouen Normandie, Cadastre – Communes (the DGFiP cadastre;
  licence not stated by the publisher).
- Lorient: Ville de Lorient, Découpage géographique des quartiers, through
  opendata56.fr, Licence Ouverte 2.0; its quartiers dissolved into one.
- Anglet: Etalab geo API (IGN Admin Express), Licence Ouverte 2.0.
- Antibes, Arles, Carcassonne, Colmar, Lourdes, Saint-Malo: Etalab geo API
  (IGN Admin Express), Licence Ouverte 2.0.
- L'Union, Quint-Fonsegrives, Colomiers, Tournefeuille, Blagnac, Cugnaux, Balma,
  Saint-Orens-de-Gameville: Toulouse Métropole, Communes, Licence Ouverte v2.0
  (Etalab).
- Ramonville-Saint-Agne: Etalab geo API (IGN Admin Express), Licence Ouverte 2.0.
- Anderlecht, Auderghem, Berchem-Sainte-Agathe, Etterbeek, Evere, Forest, Ganshoren, Ixelles,
  Jette, Koekelberg, Molenbeek-Saint-Jean, Saint-Gilles, Saint-Josse-ten-Noode, Schaerbeek,
  Uccle, Watermael-Boitsfort, Woluwe-Saint-Lambert, Woluwe-Saint-Pierre: paradigm.brussels,
  UrbIS, Municipalities, CC0.
- Vénissieux, Caluire-et-Cuire, Vaulx-en-Velin, Bron, Oullins-Pierre-Bénite, Roubaix,
  Tourcoing, Villeneuve-d'Ascq, Marcq-en-Barœul, Lambersart, Illkirch-Graffenstaden,
  Lingolsheim, Schiltigheim, Bischheim, Saint-Martin-d'Hères, Échirolles, Meylan, Fontaine: Etalab geo API
  (IGN Admin Express), Licence Ouverte 2.0.
- Ostwald, Hœnheim, Souffelweyersheim, Geispolsheim, Eckbolsheim, Vendenheim, Eschau, La Wantzenau,
  Oberhausbergen, Fegersheim, Mundolsheim, Reichstett, Plobsheim, Wolfisheim, Holtzheim, Lampertheim,
  Lipsheim, Achenheim, Oberschaeffolsheim, Entzheim, Mittelhausbergen, Hangenbieten, Niederhausbergen,
  Blaesheim, Eckwersheim, Breuschwickersheim, Kolbsheim, Osthoffen: Etalab geo API (IGN Admin Express),
  Licence Ouverte 2.0.
- Savigny-sur-Orge, Saint-Jean, Villeneuve-Tolosane, Saint-Étienne-du-Rouvray, Maromme, Ploemeur,
  Villenave-d'Ornon, Saint-Médard-en-Jalles, Gradignan, Lormont, Eysines, Bruges, Floirac, Blanquefort,
  Le Haillan, Aubagne, Les Pennes-Mirabeau, Allauch, Fos-sur-Mer, Septèmes-les-Vallons, Plan-de-Cuques,
  Wattrelos, Loos, La Madeleine, Mons-en-Barœul, Wasquehal, Croix, Ronchin, Faches-Thumesnil, Hem,
  Wattignies, Roncq, Lys-lez-Lannoy, Mouvaux, Saint-André-lez-Lille, Marquette-lez-Lille,
  Neuville-en-Ferrain, Vertou, Couëron, Carquefou, La Chapelle-sur-Erdre, Bouguenais,
  Sainte-Luce-sur-Loire, Saint-Laurent-du-Var, La Trinité, Juvignac, Saint-Jean-de-Védas,
  Villeneuve-lès-Maguelone, Saint-Égrève, Seyssinet-Pariset, Sassenage, Le Pont-de-Claix, Eybens,
  Cournon-d'Auvergne, Chamalières, Beaumont, Aubière, Gerzat, Vandœuvre-lès-Nancy, Laxou,
  Villers-lès-Nancy, Maxéville, Saint-Priest, Rillieux-la-Pape, Décines-Charpieu, Tassin-la-Demi-Lune,
  Sainte-Foy-lès-Lyon, Saint-Genis-Laval, Saint-Fons, Écully, Francheville, Corbas, Chassieu, Feyzin,
  Chenôve, Talant, Chevigny-Saint-Sauveur, Montivilliers, Saint-Jacques-de-la-Lande, Betton, Pacé,
  Chantepie, Tinqueux, Montigny-lès-Metz, Woippy, Marly, Guipavas, Plouzané, Saint-Chamond,
  Hérouville-Saint-Clair, Ifs, Mondeville, Fillière, Joué-lès-Tours, Saint-Cyr-sur-Loire,
  Saint-Pierre-des-Corps, Saint-Avertin, Chambray-lès-Tours, La Riche, Trélazé, Avrillé, Les
  Ponts-de-Cé, Panazol, Couzeix, Allonnes, Saint-Gilles (Gard), Six-Fours-les-Plages, La Garde, La Crau,
  Ollioules, Olivet, Saint-Jean-de-Braye, Fleury-les-Aubrais, Saran, Saint-Jean-de-la-Ruelle, Le Pontet,
  Villeneuve-lès-Avignon, Vedène, Billère, Lons, Vitrolles, Gardanne, Bouc-Bel-Air, Rognac, Cabriès,
  Canet-en-Roussillon, Saint-Estève, Cabestany, Illzach, Kingersheim, Riedisheim, Pfastatt, Le
  Chesnay-Rocquencourt, Saint-Cyr-l'École, La Celle-Saint-Cloud, Le Cannet, Mandelieu-la-Napoule,
  Mougins, Vallauris, Villeneuve-Loubet, Valbonne, Biot, Tarascon, Saint-Martin-de-Crau: Etalab geo API
  (IGN Admin Express), Licence Ouverte 2.0.
- Meyzieu, Mions, Viry-Châtillon, Istres, Miramas, Port-de-Bouc, Rixheim, Wittelsheim, Wittenheim,
  Wambrechies, Le Relecq-Kerhuon, Parempuyre, Le Taillan-Médoc, Thouaré-sur-Loire, Loire-Authion, Le
  Pradet, Oissel-sur-Seine, Cagnes-sur-Mer, Vence, Guidel, Craponne, Berre-l'Étang, Fuveau,
  Gignac-la-Nerthe, Marignane, Martigues, Salon-de-Provence, Halluin, Haubourdin, Seclin, Fondettes, La
  Chapelle-Saint-Mesmin, Ingré, Bois-d'Arcy, Fontenay-le-Fleury, Châteauneuf-les-Martigues, Pélissanne,
  Lambesc: Etalab geo API (IGN Admin Express), Licence Ouverte 2.0.
- Armentières, Comines, Annœullin, Bondues, Lesquin, Leers, La Chapelle-d'Armentières, Pérenchies,
  Linselles, Houplines, Wavrin, Quesnoy-sur-Deûle, La Bassée, Santes, Sainghin-en-Weppes, Baisieux,
  Wervicq-Sud, Erquinghem-Lys, Bauvin, Bousbecque, Hallennes-lez-Haubourdin, Sequedin, Provin,
  Toufflers, Templemars, Allennes-les-Marais, Houplin-Ancoisne, Fretin, Salomé, Chéreng, Emmerin,
  Lezennes, Willems, Sainghin-en-Mélantois, Capinghem, Verlinghem, Frelinghien, Herlies,
  Fournes-en-Weppes, Lompret, Prémesques, Marquillies, Sailly-lez-Lannoy, Lannoy, Deûlémont,
  Bois-Grenier, Aubers, Illies, Forest-sur-Marque, Vendeville, Anstaing, Radinghem-en-Weppes, Don,
  Tressin, Ennetières-en-Weppes, Hantay, Gruson, Fromelles, Carnin, Péronne-en-Mélantois,
  Beaucamps-Ligny, Noyelles-lès-Seclin, Bouvines, Le Maisnil, Erquinghem-le-Sec, Englos, Wicres,
  Escobecques, Warneton: Etalab geo API (IGN Admin Express), Licence Ouverte 2.0.
- Mérignac, Pessac, Talence, Bègles, Le Bouscat, Cenon, Saint-Herblain, Rezé,
  Saint-Sébastien-sur-Loire, Orvault, Cesson-Sévigné, Saint-Grégoire, Bruz,
  Castelnau-le-Lez, Lattes, Pérols, La Seyne-sur-Mer, Hyères, La Valette-du-Var:
  Etalab geo API (IGN Admin Express), Licence Ouverte 2.0.
- L'Hospitalet de Llobregat, Badalona: Institut Cartogràfic i Geològic de Catalunya
  (ICGC), Divisions administratives, municipis 1:5 000, CC BY 4.0.
- Getafe, Alcobendas: Comunidad de Madrid, Divisiones Administrativas de la
  Comunidad de Madrid (IDEM), CC BY 4.0.
- Utebo, Cuarte de Huerva, La Puebla de Alfindén, Cadrete, María de Huerva, Villanueva de Gállego,
  Zuera, Alagón, La Muela, Tauste: Gobierno de Aragón, Instituto Geográfico de Aragón (IGEAR),
  Límites administrativos de Aragón, municipios (Aragón Open Data), CC BY 4.0 (Utebo's, Cuarte de
  Huerva's, Cadrete's, María de Huerva's, Villanueva de Gállego's and La Muela's less the cells
  Zaragoza's tiled area already holds).
- Almada, Oeiras, Braga, Coimbra, Faro, Funchal: Direção-Geral do Território, Carta Administrativa Oficial de
  Portugal (CAOP 2025), CC BY 4.0.
- Sesto San Giovanni, Monza: ISTAT, Confini delle unità amministrative a fini
  statistici al 1° gennaio 2025, CC BY 4.0.
- Bagheria, Monreale, Carini, Misilmeri, Villabate, Ficarazzi, Capaci, Belmonte Mezzagno,
  Altofonte, Isola delle Femmine, Torretta: ISTAT, Confini delle unità amministrative a fini
  statistici al 1° gennaio 2025, CC BY 4.0 (Monreale's, Belmonte Mezzagno's, Altofonte's and
  Torretta's less what Palermo's outline already holds).
- Amstelveen, Haarlem: CBS, Wijken en buurten 2025 (gemeenten, through PDOK),
  CC BY 4.0.
- Schiedam, Delft, Rijswijk: CBS, Wijken en buurten 2025 (gemeenten, through PDOK),
  CC BY 4.0 (Schiedam's less the cells Rotterdam's tiled area already holds).
- Groningen, Tilburg, Almere, Breda, Nijmegen, Arnhem, Maastricht, Leiden: CBS, Wijken en buurten 2025 (gemeenten,
  through PDOK), CC BY 4.0.
- Santa Coloma de Gramenet, Cornellà de Llobregat, Esplugues de Llobregat, Sant Adrià de
  Besòs: Institut Cartogràfic i Geològic de Catalunya (ICGC), Divisions administratives,
  municipis 1:5 000, CC BY 4.0.
- Sant Boi de Llobregat, El Prat de Llobregat, Viladecans, Castelldefels, Gavà, Sant Feliu de
  Llobregat, Sant Joan Despí, Sant Just Desvern, Molins de Rei, Sant Cugat del Vallès,
  Cerdanyola del Vallès, Ripollet, Montcada i Reixac, Sabadell, Terrassa, Mataró: Institut
  Cartogràfic i Geològic de Catalunya (ICGC), Divisions administratives, municipis 1:5 000,
  CC BY 4.0 (El Prat's, Sant Cugat's, Cerdanyola's and Montcada's less the cells Barcelona's
  tiled area already holds).
- Vila Nova de Gaia, Matosinhos: Direção-Geral do Território, Carta Administrativa Oficial
  de Portugal (CAOP 2025), CC BY 4.0 (Vila Nova de Gaia's less the cells Porto's tiled
  area already holds).
- Salford, Trafford, Gateshead, Sefton, Wirral: Office for National Statistics, Local
  Authority Districts (December 2025) Boundaries UK BFC, simplified to 2 m (less the
  cells Manchester's and Liverpool's tiled areas already hold). Source: Office for
  National Statistics licensed under the Open Government Licence v.3.0. Contains OS
  data © Crown copyright and database right 2025.
- Brighton and Hove, Oxford, Cambridge (each the whole city), Bournemouth, Portsmouth, Southampton, Wakefield, York, Norwich, Derby, Plymouth, Milton Keynes, Exeter, Henley-on-Thames (South Oxfordshire) (each the whole
  district): Office for National
  Statistics, Local Authority Districts (December 2025) Boundaries UK BFC, simplified to
  2 m. Source: Office for National Statistics licensed under the Open Government Licence
  v.3.0. Contains OS data © Crown copyright and database right 2025.
- Cork, Galway (each the whole city): © Tailte Éireann, Local Authorities – National
  Statutory Boundaries – Ungeneralised 2026, CC BY 4.0, simplified to 2 m (Galway's
  islets in the bay left out).
- Dún Laoghaire–Rathdown, South Dublin, Fingal: © Tailte Éireann, Administrative Areas –
  OSi National Statutory Boundaries (2019), CC BY 4.0, simplified to 2 m (less the
  cells Dublin's tiled area already holds).
- Vernier, Lancy, Meyrin, Carouge, Onex, Thônex, Le Grand-Saconnex, Chêne-Bougeries:
  « Données SITG », Communes (accès libre).
- Offenbach am Main: © BKG (2026) CC BY 4.0, Verwaltungsgebiete 1:25 000 (VG25), Datenquellen:
  https://sg.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg25.pdf (less the
  cells Frankfurt's tiled area already holds).
- Münster, Aachen, Freiburg, Heidelberg, Karlsruhe, Mainz, Wiesbaden, Kiel, Lübeck, Rostock, Erfurt, Jena,
  Regensburg, Würzburg: © BKG (2026) CC BY 4.0, Verwaltungsgebiete 1:25 000 (VG25), Datenquellen:
  https://sg.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg25.pdf (each municipality).
- Braunschweig, Göttingen, Chemnitz, Halle (Saale), Magdeburg, Potsdam, Kassel, Darmstadt, Saarbrücken, Ulm, Konstanz,
  Gelsenkirchen, Oberhausen, Mönchengladbach, Krefeld, Osnabrück, Oldenburg, Wolfsburg, Hagen, Erlangen, Heilbronn,
  Koblenz, Wangen im Allgäu, Eriskirch, Oberkochen, Barsbüttel, Schwentinental, Bad Langensalza,
  Mülheim an der Ruhr, Siegbach, Murrhardt, Schwabhausen, Jettingen-Scheppach, Langdorf, Tharandt, Preist, Eisenach (Eifel), Ralingen, Gimbweiler, Nohfelden: © BKG (2026) CC BY 4.0, Verwaltungsgebiete 1:25 000 (VG25),
  Datenquellen: https://sg.geodatenzentrum.de/web_public/gdz/datenquellen/datenquellen_vg25.pdf (each municipality).
- Vantaa: Helsingin seudun kunnat and HSY, Seutukartta (Helsinki Region Map), kuntarajat,
  version of 2023-12-09, through Helsinki's open data; Seudullinen avoimen tietoaineiston
  lisenssi 1.0 (less the cells Helsinki's tiled area already holds).
- Gentofte: © OpenStreetMap contributors, ODbL (the kommune's administrative boundary).
- Hvidovre, Rødovre, Tårnby, Gladsaxe, Herlev, Ballerup, Brøndby, Glostrup, Albertslund, Lyngby-Taarbæk,
  Dragør, Vallensbæk, Ishøj, Høje-Taastrup, Rudersdal, Furesø, Greve, Hørsholm:
  © OpenStreetMap contributors, ODbL (each kommune's administrative boundary, less the cells Copenhagen's and Gentofte's tiled areas already hold).
- Diemen, Ouder-Amstel, Zaanstad, Landsmeer, Oostzaan, Haarlemmermeer, Waterland, Purmerend, Aalsmeer,
  Uithoorn, Heemstede, Bloemendaal, Zandvoort, Velsen, Beverwijk, Heemskerk, Wormerland, Edam-Volendam,
  Gooise Meren:
  CBS, Wijken en buurten 2025 (gemeenten, through PDOK), CC BY 4.0 (less the cells Amsterdam's tiled area already holds).
- Amadora, Odivelas, Loures, Cascais, Sintra, Seixal, Barreiro, Moita, Montijo, Vila Franca de Xira, Alcochete:
  Direção-Geral do Território, Carta Administrativa Oficial de Portugal (CAOP 2025), CC BY 4.0 (less the cells Lisbon's
  tiled area already holds; Montijo's part on the Tagus, Alcochete's west of 8.9° W, Vila Franca de Xira's west of the Tagus).
- Peristeri, Kallithea, Nea Smyrni, Zografou, Aigaleo, Nea Ionia, Agioi Anargyroi-Kamatero,
  Vyronas, Galatsi: Hellenic Statistical Authority (ELSTAT), Kallikratis municipalities,
  2021 census digital boundaries (licence not stated by the publisher), each less the
  cells Athens's tiled area already holds.
- San José (Costa Rica, `san-jose-cr.geojson`): © OpenStreetMap contributors,
  ODbL (the cantón's administrative boundary).
- Thessaloníki: Δήμος Θεσσαλονίκης, δημοτικές κοινότητες (the municipality's
  open licence); dissolved into one.
- Vancouver: City of Vancouver, City boundary. Contains information licensed
  under the Open Government Licence – Vancouver.
- Vaughan, for its heights row: The Regional Municipality of York, Municipal Boundaries, Open
  Government Licence – York Region.
- Edmonton, for its heights row: City of Edmonton, City of Edmonton – Corporate Boundary. Contains
  information licensed under the Open Government Licence – City of Edmonton.
- Adelaide (the City of Adelaide): Government of South Australia, Local
  Government Areas (Location SA, CC BY 3.0 AU).
- Yarra: Based on Australian Bureau of Statistics data, Local Government
  Areas (ASGS 2021), CC BY 4.0.
- Murcia, Córdoba, Szczecin: © OpenStreetMap contributors, ODbL (each
  municipality's administrative boundary); Córdoba's San Rafael de Navallana
  reservoir and Szczecin's Lake Dąbie left out (© OpenStreetMap contributors, ODbL).
- The other whole-city files made since 2026-10-15 (Rome to Johannesburg, Zurich
  to Poznań): © OpenStreetMap contributors, ODbL (each municipality's
  administrative boundary), cut to land with the OSM land polygons
  (osmdata.openstreetmap.de, ODbL).
- Berlin: Geoportal Berlin, ALKIS Land Berlin, Datenlizenz Deutschland –
  Zero 2.0.
- New York: NYC Department of City Planning, Borough Boundaries, NYC Open
  Data (licence not stated by the publisher).
- Istanbul: General Command of Mapping (Türkiye), administrative
  boundaries through OCHA (COD-AB), CC BY-IGO.
- Kharkiv, Odesa, Dnipro, Zaporizhzhia, Lviv, Kryvyi Rih, Vinnytsia (each
  hromada): State Scientific Production Enterprise "Kartographia" (Ukraine),
  administrative boundaries through OCHA (COD-AB), CC BY-IGO.
- Ciudad Nezahualcóyotl, Puebla, Monterrey, Naucalpan de Juárez, Tonalá,
  Toluca, Xalapa, Veracruz (each municipio): Instituto Nacional de Estadística
  y Geografía (INEGI), administrative boundaries through OCHA (COD-AB),
  CC BY-IGO.
- Guadalajara, San Pedro Tlaquepaque (each municipio, less what Zapopan's and Tonalá's
  outlines hold): Instituto Nacional de Estadística y Geografía (INEGI), administrative
  boundaries through OCHA (COD-AB), CC BY-IGO.
- Guatemala City, Villa Nueva (each municipio): Coordinadora Nacional para la
  Reducción de Desastres (CONRED), administrative boundaries through OCHA
  (COD-AB), CC BY-IGO.
- Santo Domingo (the Distrito Nacional): Oficina Nacional de Estadística
  (República Dominicana), administrative boundaries through OCHA (COD-AB),
  CC BY-IGO.
- Lagos (its 16 metropolitan local government areas, dissolved into one):
  Office of the Surveyor General of the Federation (Nigeria), administrative
  boundaries through OCHA (COD-AB), CC BY-IGO.
- Lahore (the district): Pakistan Bureau of Statistics through the World Food
  Programme, administrative boundaries through OCHA (COD-AB), CC BY-IGO.
- Cairo (the governorate's qisms without its "Zemam Out" desert, dissolved):
  Central Agency for Public Mobilization and Statistics (CAPMAS), administrative
  boundaries through OCHA (COD-AB), CC BY-IGO.
- Sarajevo (Centar, Novi Grad, Novo Sarajevo and Stari Grad, dissolved):
  Federal Administration for Geodetic and Real Property Affairs (Bosnia and
  Herzegovina), administrative boundaries through OCHA (COD-AB), CC BY-IGO.
- Chisinau (the municipality): UNHCR, administrative boundaries through OCHA
  (COD-AB), CC BY-IGO.
- Plovdiv, Varna (each municipality): UNICEF, administrative boundaries through
  OCHA (COD-AB), CC BY-IGO.
- Constanța, Iași (each municipiu): ANCPI (Agenția Națională de Cadastru și
  Publicitate Imobiliară), Limite UAT, 2021-12-23, Licența pentru o Guvernare
  Deschisă v1.0.
- Bari: ISTAT, Confini delle unità amministrative a fini statistici al 1°
  gennaio 2025, CC BY 4.0.
- Malmö (its DeSO areas, dissolved): Statistics Sweden (SCB), DeSO –
  Demografiska statistikområden, CC BY 4.0.
- Belfast: Office for National Statistics, Local Authority Districts (December
  2025) Boundaries UK BFC, Open Government Licence v3.0. Contains OS data ©
  Crown copyright and database right 2025.
- Newcastle (New South Wales): Based on Australian Bureau of Statistics data,
  Local Government Areas (ASGS 2021), CC BY 4.0.
- Santiago de Querétaro (the municipio): Instituto Nacional de Estadística y
  Geografía (INEGI), administrative boundaries through OCHA (COD-AB), CC BY-IGO.
- Tehran, Havana: © OpenStreetMap contributors, ODbL (each municipality's
  administrative boundary, relations 6663864 and 1854615).
- Varna, Constanța, Bari, Malmö, Belfast and Havana are cut to land with the
  OSM land polygons (osmdata.openstreetmap.de), © OpenStreetMap contributors,
  ODbL.
- Aurora, Milwaukee, Cleveland, Mesa, Charlotte, Dallas, Saint Paul, Sacramento,
  Kansas City, Tampa, Raleigh, Colorado Springs, Albuquerque, Fresno,
  Indianapolis (the consolidated city), Tulsa, Lexington (the urban county),
  Jacksonville, San Antonio, Fort Worth, Oklahoma City, New Orleans and San Juan
  (the municipio): U.S. Census Bureau, TIGER/Line places and counties through
  TIGERweb, lakes, bays and sea of 1 km² or more left out with TIGER's areal
  hydrography (public domain).
- Santa Monica, West Hollywood, Beverly Hills, Culver City, Pasadena, Glendale,
  Miami Beach, Coral Gables, Berkeley, Jersey City, Hoboken, Evanston, Oak Park,
  Bellevue, Alexandria and Decatur (each the whole city or village): U.S. Census
  Bureau, TIGER/Line places through TIGERweb, lakes, bays and sea of 1 km² or
  more left out with TIGER's areal hydrography (public domain).
- Richmond (Virginia), Madison, Tacoma, Providence, Spokane, Boulder, Ann Arbor,
  Santa Barbara (each the whole city): U.S. Census Bureau, TIGER/Line places
  through TIGERweb, lakes, bays and sea of 1 km² or more left out with TIGER's
  areal hydrography (public domain).
- Asheville, St. Petersburg (Florida), Charleston (South Carolina), Des Moines,
  Boise (each the whole city): U.S. Census Bureau, TIGER/Line places through
  TIGERweb, lakes, bays and sea of 1 km² or more left out with TIGER's areal
  hydrography (public domain).
- Athens (Georgia; the unified government's balance), Ithaca (each the whole
  city): U.S. Census Bureau,
  TIGER/Line places through TIGERweb, lakes, bays and sea of 1 km² or more left
  out with TIGER's areal hydrography (public domain).
- Salt Lake City, St. Louis, Buffalo, New Haven, Rochester (New York),
  El Paso, Santa Fe (each the whole city): U.S. Census Bureau,
  TIGER/Line places through TIGERweb, lakes, bays and sea of 1 km² or more left
  out with TIGER's areal hydrography (public domain).
- Napoleon (Ohio), La Habra, Santa Ana, Tustin, Rosemead, Temple City, Hartford (each the
  whole city), West Hartford, North Tustin (each the census-designated place), Alameda (less
  what Oakland's outline holds): U.S. Census Bureau, TIGER/Line places through TIGERweb,
  water of 1 km² or more left out with TIGER's areal hydrography (public domain).
- Nicosia, Limassol, Larnaca, Paphos (each the whole municipality; Nicosia's south of the
  buffer zone): Department of Lands and Surveys (Cyprus), Administrative Boundaries of
  Municipalities and Communities (August 2024), CC BY 4.0; the buffer zone and the areas
  north of it, and the coastline: © OpenStreetMap contributors, ODbL.
- Laval, Longueuil, Burnaby, Victoria, Kitchener, Regina, Saskatoon, Surrey, Kelowna,
  Dorval (with L'Île-Dorval), Pointe-Claire, Dollard-des-Ormeaux, Kirkland, Beaconsfield (with Baie-D'Urfé),
  Sainte-Anne-de-Bellevue (with Senneville), Montréal-Est, Saint-Lambert, Brossard, Boucherville, Saint-Bruno-
  de-Montarville, Sainte-Julie, La Prairie, Candiac, Delson, Sainte-Catherine, Saint-Constant, Châteauguay,
  Repentigny (with Charlemagne), Terrebonne, Rosemère (with Lorraine and Bois-des-Filion), Sainte-Thérèse,
  Boisbriand, Blainville, Saint-Eustache, Deux-Montagnes: Statistics Canada, 2026 Census cartographic
  boundary files, census subdivisions, Open Government Licence – Canada.
- Ho Chi Minh City, Karachi, Mexico City, Dubai, Tijuana, Zapopan, Mérida,
  Cancún, San Luis Potosí, Mazatlán, Tegucigalpa, San Pedro Sula, Gold Coast,
  Logan City, Canberra, Panama City, Santiago de Cuba, Holguín, Tirana,
  Pristina, Skopje, Halifax (each its built-up area): European Commission,
  Joint Research Centre (JRC), GHS-SMOD R2023A (2025 epoch) and GHS-UCDB
  R2024A, CC BY 4.0, held to the municipality where one is named below.
- Ho Chi Minh City (the city of 2024, before the 2025 merger: its 24
  districts, dissolved): OCHA ROAP and the Government of Viet Nam,
  administrative boundaries (2020) through geoBoundaries, CC BY 3.0 IGO.
- Karachi (its six districts, dissolved): Pakistan Bureau of Statistics
  through the World Food Programme, administrative boundaries through OCHA
  (COD-AB), CC BY-IGO.
- Dubai (the emirate): Federal Competitiveness and Statistics Centre (United
  Arab Emirates), administrative boundaries through OCHA (COD-AB), CC BY-IGO.
- Mexico City (the entity), Tijuana, Zapopan, Mérida, Cancún (Benito Juárez),
  San Luis Potosí, Mazatlán (each municipio): Instituto Nacional de
  Estadística y Geografía (INEGI), administrative boundaries through OCHA
  (COD-AB), CC BY-IGO.
- Tlalnepantla de Baz, Ecatepec de Morelos, Huixquilucan, Atizapán de Zaragoza, Cuautitlán Izcalli,
  Cuautitlán, Coacalco de Berriozábal, Tultitlán, Chimalhuacán, Los Reyes La Paz, Chicoloapan, Ixtapaluca,
  Valle de Chalco Solidaridad, Chalco (each municipio):
  Instituto Nacional de Estadística y Geografía (INEGI), administrative boundaries through OCHA (COD-AB), CC BY-IGO.
- Tegucigalpa (the Distrito Central), San Pedro Sula (each municipio): Sistema
  Nacional de Información Territorial (Honduras), administrative boundaries
  through OCHA (COD-AB), CC BY-IGO.
- Gold Coast, Logan City, Canberra (with the Unincorporated ACT): Based on
  Australian Bureau of Statistics data, Local Government Areas (ASGS 2021),
  CC BY 4.0.
- These 22 are cut to land with the OSM land polygons
  (osmdata.openstreetmap.de), © OpenStreetMap contributors, ODbL.
- Hobart, Wollongong, Geelong, Cairns (each its built-up area: the Urban Centre in the
  municipality): Based on Australian Bureau of Statistics data, Urban Centres
  and Localities and Local Government Areas (ASGS 2021), CC BY 4.0.
- Port Phillip, Stonnington, Merri-bek, Darebin, Maribyrnong, Moonee Valley, Boroondara, Glen Eira,
  Bayside, Monash, Whitehorse, Hobsons Bay, Kingston (Victoria), Manningham, Banyule, Brimbank,
  Maroondah, Knox, Greater Dandenong, Frankston (each its municipality),
  Wyndham, Casey, Hume, Whittlesea, Melton, Mornington Peninsula, Cardinia, Nillumbik,
  Yarra Ranges (each its municipality's urban area, within and just around the urban growth
  boundary): State of Victoria (Department of Transport and Planning), Vicmap Admin and Vicmap
  Planning, CC BY 4.0.
- Parramatta, Blacktown, Cumberland, Fairfield, Canterbury-Bankstown, Strathfield, Burwood, Canada Bay,
  Inner West, Georges River, Bayside (New South Wales), Randwick, Sutherland Shire, Northern Beaches, Mosman, Willoughby,
  Lane Cove, Ryde, Ku-ring-gai, Hornsby, The Hills, Liverpool (New South Wales), Campbelltown, Camden, Penrith
  (each the council area, simplified): © State of New South Wales (Spatial Services, a business unit of the
  Department of Customer Service NSW), NSW Administrative Boundaries Theme, Local Government Area, CC BY 4.0.
- Sunshine Coast (its built-up area): Based on Australian Bureau of Statistics data,
  Urban Centres and Localities (ASGS 2021), CC BY 4.0.
- Durban (the main places Durban, Umhlanga and Westville), Pretoria (the main places
  Pretoria and Centurion): Statistics South Africa, Census 2011 sub places (UCT
  Libraries' republication); Stats SA is the source of the basic data.
- Dunedin, Tauranga, Hamilton (New Zealand), Napier–Hastings (each its built-up area):
  Stats NZ, Urban Rural 2023, CC BY 4.0.
- Busan, Incheon, Daegu, Daejeon (each city's districts, its counties left out), Taichung,
  Kaohsiung, Tainan, New Taipei (each the districts of the city before the 2010 mergers; New
  Taipei's ten former county-administered cities): © OpenStreetMap contributors, ODbL (the
  districts' administrative boundaries, cut to land with the OSM land polygons from
  osmdata.openstreetmap.de).
- Buenos Aires: Gobierno de la Ciudad de Buenos Aires, Perímetro,
  CC BY 2.5 AR.
- Milan: Comune di Milano, Confini amministrativi del Comune di Milano,
  CC BY 4.0.
- Rome (Roma Capitale, the Vatican left out): ISTAT, Confini delle unità
  amministrative a fini statistici al 1° gennaio 2025, CC BY 4.0.
- Cupertino: City of Cupertino, City Boundary (licence not stated by the
  publisher).
- Tel Aviv: Tel Aviv-Yafo Municipality open data, city boundary (free to
  share and adapt with credit).
- Jerusalem: © OpenStreetMap contributors, ODbL (the municipality's
  administrative boundary).
- Be'er Sheva, Haifa, Minneapolis, Mississauga, Netanya, Newcastle upon Tyne,
  Rishon LeZion, San Diego, Taipei, Markham, Hamilton, London (Ontario),
  Winnipeg, Québec, Essen, Dortmund, Wuppertal, Duisburg, Bochum, Bielefeld, Bonn,
  Hannover, Augsburg, Brno, Wellington, Catania, Tucson, Leipzig, Dresden, Mannheim, Bremen, Detroit, Pittsburgh,
  Columbus, Anaheim, Las Vegas, Long Beach, Cincinnati, Nashville, Louisville, Phoenix, Omaha, Memphis,
  Riverside, Lublin, Bydgoszcz, Radom, Białystok, Katowice, Gdynia, Częstochowa, Espoo, Graz,
  Tallinn, Gdańsk, Portland, Baltimore,
  Orlando, Houston, San Salvador:
  © OpenStreetMap contributors, ODbL (each municipality's
  administrative boundary).
- Pärnu, Žilina, Nitra, Košice, Prešov, Split, Rijeka, Dubrovnik, Novi Sad, Piraeus, Cluj-Napoca, Timișoara, Brașov,
  Banja Luka, Mostar, Podgorica, Valletta (the Port and Eastern regions), Durrës, Shkodër, Kaunas, Craiova, Kfar Saba, Volders, Wattens, Tulfes,
  Vicenza, Torri di Quartesolo, Lonigo, Preganziol, Paese, Zero Branco, Carate Brianza, San Pietro Clarenza,
  Alessandria della Rocca, Ásotthalom, Rača, Rovišće, Inverigo: © OpenStreetMap
  Alessandria della Rocca, Čukarica (less what Belgrade's outline holds): © OpenStreetMap
  contributors, ODbL (each one's administrative boundary).
- Aarhus, Odense, Aalborg, Tampere, Turku, Bergen, Trondheim, Tartu, Uppsala: © OpenStreetMap
  contributors, ODbL (each municipality's administrative boundary, cut to land with the OSM land polygons from
  osmdata.openstreetmap.de, lakes of 1 km² or more left out).
- Oulu (its built-up area): Tilastokeskus, Väestöruutuaineisto 1 km × 1 km 2025 (CC BY 4.0), the squares of 100
  residents or more in clusters of 3 km² or more, within the municipality's OSM boundary cut to land as above.
- Abu Gosh, Albireh, Azor, Bat Yam, Beit Sahur, Beitar Ilit, Bethlehem,
  Bnei Brak, Giv'at Ze'ev, Givat Shmuel, Givatayim, Har Adar, Kiryat Ono,
  Maale Adumim, Mevaseret Zion, Or Yehuda, Petah Tikva, Ramallah, Ramat
  HaSharon: © OpenStreetMap contributors, ODbL (each municipality's
  administrative boundary).
- Montréal (the agglomeration, `montreal.geojson`): Ville de Montréal,
  Limites administratives de l'agglomération de Montréal (arrondissements
  et villes liées), CC BY 4.0; its 34 polygons dissolved into one.
- Hong Kong (the SAR's land, `hong-kong.geojson`): Census and Statistics
  Department, 2021 Population Census (Statistics and Boundaries of District
  Council Districts), through the Common Spatial Data Infrastructure portal;
  CSDI Portal Terms and Conditions ("You are allowed to browse, download,
  distribute, reproduce, hyperlink to and print the Data for both commercial
  and non-commercial purposes on a free-of-charge basis", with the source
  identified); its 18 districts dissolved into one.
- Santiago (the communes of Santiago, Providencia, Las Condes and Ñuñoa, dissolved), Valparaíso,
  Viña del Mar (each its populated area within its commune): Biblioteca del Congreso Nacional de
  Chile, Mapas vectoriales, Comunas and Áreas Pobladas ("Las personas o instituciones pueden usar
  libremente esta información, señalando como fuente a la Biblioteca del Congreso Nacional de Chile").
- Montevideo (the department): Intendencia de Montevideo, Departamentos (its WFS; licence not
  stated by the publisher).
- Córdoba (Argentina), Rosario, Mendoza (each municipio): Instituto Geográfico Nacional
  (Argentina), Municipios (its WFS: free reuse and redistribution under Article 2 of Law 27.275).
- Curitiba, Porto Alegre, Florianópolis, Belo Horizonte (each município): Instituto Brasileiro de
  Geografia e Estatística (IBGE), Malhas territoriais (licence not stated by the publisher).
- Brasília (the Regiões Administrativas Plano Piloto, Sudoeste/Octogonal and Cruzeiro, within the
  2023 urban footprint): IDE-DF, Regiões Administrativas and DF Mancha Urbana 2023 (licence not
  stated by the publisher).
- Medellín (its 16 comunas, dissolved): Alcaldía de Medellín, Departamento Administrativo de
  Planeación, Comunas y Corregimientos (licence not stated by the publisher).
- Cali (the urban perimeter): Alcaldía de Santiago de Cali, IDESC, POT 2014 Perímetro urbano
  (licence not stated by the publisher).
- Quito (its 32 urban parishes, dissolved): Municipio del Distrito Metropolitano de Quito,
  Instituto de Investigación de la Ciudad, Límite Parroquial (licence not stated by the publisher).
- Salvador, Fortaleza, Recife, Campinas, Niterói (each município), Belém, São Bernardo do Campo,
  Santo André (the urban part of each município): Instituto Brasileiro de Geografia e Estatística
  (IBGE), Malhas territoriais (licence not stated by the publisher).
- São João de Meriti, Nilópolis, Belford Roxo (each município), São Gonçalo, Duque de Caxias,
  Nova Iguaçu, Mesquita (the built-up part of each município): Instituto Brasileiro de Geografia e Estatística
  (IBGE), Malhas territoriais and Áreas Urbanizadas do Brasil 2022 (licence not stated by the publisher).
- La Plata (the urban part of the partido): Instituto Geográfico Nacional (Argentina), Municipios
  (its WFS: free reuse and redistribution under Article 2 of Law 27.275).
- Callao (the Constitutional Province), Arequipa (the built-up part of its province), Asunción (the
  Capital District), Cochabamba, Santa Cruz de la Sierra (the urban part of each municipio),
  Guayaquil (the urban part of the city), Concepción (the built-up part of its province):
  © OpenStreetMap contributors, ODbL (each administrative boundary).

**Neighbourhood boundaries (`boundaries/`, by the `source` key)**
- OSM (Barcelona, Belgrade, Budapest, Delhi, Istanbul, Jerusalem, Kraków,
  Kuala Lumpur, Kyiv, Manila, San José, Warsaw): © OpenStreetMap contributors, ODbL.
- Paris: Ville de Paris, Quartiers administratifs, ODbL.
- IGN (Paris, the petite couronne's communes): IGN, ADMIN EXPRESS, Licence
  Ouverte 2.0.
- Lyon: Ville de Lyon, Périmètres des conseils de quartier (data.grandlyon.com),
  Licence Ouverte 2.0.
- Marseille: Datactivist, quartiers de Marseille (Métropole Aix-Marseille-Provence
  open data), Licence Ouverte 2.0.
- Toulouse: Mairie de Toulouse, grands quartiers, Licence Ouverte 2.0.
- Aix-en-Provence: IGN, Contours... IRIS®, grouped into quartiers, Licence Ouverte /
  Open Licence version 2.0.
- Ajaccio: IGN, Contours... IRIS®, grouped into quartiers, Licence Ouverte / Open Licence
  version 2.0.
- Amiens: IGN, Contours... IRIS®, grouped into quartiers, Licence Ouverte / Open Licence
  version 2.0.
- Amsterdam: Gemeente Amsterdam, wijken, CC0 1.0.
- Angers: Angers Loire Métropole, quartiers de la Ville d'Angers (data.angers.fr), Open
  Database License (ODbL).
- Annecy: IGN, Contours... IRIS®, grouped into quartiers, Licence Ouverte / Open Licence
  version 2.0.
- Antwerp: Copyright Stad Antwerpen, wijken (the city's terms of use).
- Athens: City of Athens, neighbourhoods, CC BY 4.0.
- Auckland: Sourced from the LINZ Data Service and licensed for reuse under the
  CC BY 4.0 licence (NZ Suburbs and Localities).
- Avignon: Ville d'Avignon, limites des mairies de quartier (DataSud), Licence Ouverte /
  Open Licence version 2.0.
- Basel: Geodaten Kanton Basel-Stadt, Wohnviertel, CC BY 4.0.
- Bayonne: Ville de Bayonne, quartiers officiels, Licence Ouverte / Open Licence version
  2.0.
- Berlin: Geoportal Berlin, ALKIS Berlin Ortsteile, Datenlizenz Deutschland –
  Zero 2.0.
- Besançon: Grand Besançon Métropole, quartiers de la Ville de Besançon (licence not
  stated by the publisher).
- Biarritz: IGN, Contours... IRIS®, grouped into quartiers, Licence Ouverte / Open Licence
  version 2.0.
- Bilbao: Fuente de los datos: Ayuntamiento de Bilbao, barrios (GeoBilbao), Creative Commons
  Reconocimiento 3.0 España (CC BY 3.0 ES).
- Bogotá: Unidad Administrativa Especial de Catastro Distrital (IDECA), UPZ,
  CC BY 4.0.
- Bologna: Comune di Bologna - U.I. Ufficio Comunale di Statistica, aree statistiche,
  CC BY 4.0.
- Bordeaux: Ville de Bordeaux, secteurs de vie (Bordeaux Métropole open data),
  Licence Ouverte.
- Boston: Boston Maps (Analyze Boston), BPDA Neighborhood Boundaries, Open Data
  Commons Public Domain Dedication and License (PDDL).
- Bratislava: Magistrát hlavného mesta SR, Bratislava, mestské časti, CC BY 4.0.
- Brest: Brest métropole, quartiers administratifs de Brest, Licence Ouverte / Open
  Licence version 2.0.
- Brisbane: © Brisbane City Council 2025 © State of Queensland (Department of
  Resources) 2025, suburb boundaries, CC BY 4.0.
- Brussels: Ville de Bruxelles, ibsa.brussels, perspective.brussels, Monitoring
  des quartiers, CC0 1.0.
- Buenos Aires: Gobierno de la Ciudad de Buenos Aires, barrios, CC BY 2.5 AR.
- Caen: IGN, Contours... IRIS®, grouped into quartiers, Licence Ouverte / Open Licence
  version 2.0.
- Cannes: Mairie de Cannes, quartiers politiques (data.cannes.fr), Licence Ouverte.
- Cape Town: City of Cape Town, Corporate GIS, major suburbs (through the Western
  Cape Government's mirror; the City's open data terms of use).
- Chicago: City of Chicago Data Portal, Boundaries – Neighborhoods. "This site
  provides applications using data that has been modified for use from its
  original source, www.cityofchicago.org, the official website of the City of
  Chicago. The City of Chicago makes no claims as to the content, accuracy,
  timeliness, or completeness of any of the data provided at this site. The
  data provided at this site is subject to change at any time. It is
  understood that the data provided at this site is being used at one's own
  risk."
- Clermont-Ferrand: IGN, Contours... IRIS®, Licence Ouverte / Open Licence version 2.0.
- Copenhagen: Københavns Kommune, kvarterer, CC BY 4.0.
- Dijon: Dijon métropole, ateliers de quartiers de Dijon (Open Dijon), Licence Ouverte
  Version 2.0.
- Dhaka: Bangladesh Bureau of Statistics (BBS), OCHA ROAP, 2015 thanas and upazilas
  (through geoBoundaries), Creative Commons Attribution 3.0 Intergovernmental
  Organisations (CC BY 3.0 IGO).
- Dublin: Dublin City Council, electoral divisions (Smart Dublin), Creative
  Commons Attribution.
- Edinburgh: Copyright City of Edinburgh Council, contains Ordnance Survey data
  © Crown copyright and database right 2026, natural neighbourhoods, Open
  Government Licence v3.0.
- Florence: Comune di Firenze, aree elementari 2021, Creative Commons Attribuzione
  4.0 Internazionale (CC-BY 4.0).
- Frankfurt: quelle: Stadt Frankfurt am Main, www.frankfurt.de, Stadtteile (WFS
  Stadtgebietsgliederung), Datenlizenz Deutschland – Namensnennung – Version 2.0.
- Geneva: « Données SITG », secteurs statistiques, extracted at each build
  (accès libre).
- Ghent: Stad Gent, stadswijken, Modellicentie Gratis Hergebruik.
- Glasgow: Glasgow City Council, community council areas, Open Government
  Licence v3.0; Crown copyright and database right 2022, licensed under the One
  Scotland Mapping Agreement.
- Gothenburg, Stockholm: Statistiska centralbyrån (SCB), RegSO 2025, CC0.
- Grenoble: Ville de Grenoble, unions de quartier (data.metropolegrenoble.fr), Open
  Data Commons Open Database License 1.0.
- Hamburg: Freie und Hansestadt Hamburg, Landesbetrieb Geoinformation und
  Vermessung (LGV), Stadtteile, Datenlizenz Deutschland – Namensnennung – 2.0.
- Helsinki: Helsingin kaupunki, kaupunkimittauspalvelut, osa-alueet, CC BY 4.0.
- Johannesburg: Statistics South Africa, Census 2011 sub places (UCT Libraries'
  republication); Stats SA is the source of the basic data.
- La Rochelle: Ville de La Rochelle, comités de quartier (opendata.agglo-larochelle.fr),
  data of 2012-05-23, Licence ouverte / Open Licence.
- Las Palmas: Origen de los datos: Ayuntamiento de Las Palmas de Gran Canaria, Callejero
  Municipal, barrios, Reutilización de la información del sector público para el ámbito
  del sector público estatal.
- Le Havre: Ville du Havre, conseils de quartier (Le Havre Seine Métropole open data),
  Licence ODbL.
- Le Mans: IGN, Contours... IRIS®, grouped into quartiers, Licence Ouverte / Open
  Licence version 2.0.
- Lille: Ville de Lille, limite des quartiers de Lille et de ses communes associées
  (data.lillemetropole.fr), Licence Ouverte v2.0 (Etalab).
- Limoges: Limoges Métropole, quartiers de la Ville de Limoges (licence not stated by
  the publisher).
- Lisbon: Câmara Municipal de Lisboa, Limite_Cartografia (freguesias), CC0.
- Liverpool: Liverpool City Council, Liverpool Electoral Ward Boundaries, UK Open
  Government Licence (OGL).
- London: Source: Office for National Statistics licensed under the Open
  Government Licence v.3.0, Wards (December 2024). Contains OS data © Crown
  copyright and database right 2024.
- Lorient: Lorient Agglomération, quartiers de l'aire urbaine (licence not stated by the
  publisher).
- Los Angeles: Los Angeles Times, LA Times Neighborhoods, CC BY 4.0.
- Madrid: Ayuntamiento de Madrid, barrios, CC BY 4.0.
- Málaga: Ayuntamiento de Málaga, datos abiertos, Sistema de Información
  Cartográfica – Barrio, CC BY-SA 4.0.
- Metz: Eurométropole de Metz, quartiers (DataGrandEst), Licence Ouverte / Open Licence
  Version 2.0.
- Miami: © City of Miami, Department of Innovation and Technology, GIS Team,
  Miami Neighborhoods, CC BY 4.0.
- Milan: Comune di Milano, Nuclei d'Identità Locale (NIL), CC BY 4.0.
- Montpellier: Montpellier Méditerranée Métropole, sous-quartiers de Montpellier (producer
  OpenStreetMap), Open Data Commons Open Database License (ODbL).
- Montréal: Ville de Montréal, quartiers de référence en habitation, CC BY 4.0.
- Munich: Landeshauptstadt München – GeodatenService, Stadtbezirke, Datenlizenz
  Deutschland – Namensnennung – 2.0.
- Nancy: Métropole du Grand Nancy, quartiers des communes du Grand Nancy (Ville de
  Nancy's quartiers; licence not stated by the publisher).
- Nantes: Nantes Métropole, quartiers de la ville de Nantes, Licence Ouverte.
- Naples: Comune di Napoli, territorio cittadino suddiviso in quartieri, IODL 2.0.
- New York: NYC Department of City Planning (DCP), 2020 Neighborhood Tabulation
  Areas, NYC Open Data (licence not stated by the publisher).
- Nice: IGN, Contours... IRIS®, grouped into quartiers, Licence Ouverte / Open Licence
  version 2.0.
- Nîmes: Nîmes Métropole, Comités de Quartiers de Nîmes (licence not stated by the
  publisher).
- Orléans: IGN, Contours... IRIS®, grouped into quartiers, Licence Ouverte / Open
  Licence version 2.0.
- Osaka, Tokyo, Yokohama, Kawasaki, Saitama, Nagoya, Kyoto, Kobe, Hiroshima, Fukuoka,
  Kitakyushu, Sendai, Sapporo, Chiba, Sagamihara, Shizuoka, Hamamatsu, Niigata, Kanazawa, Okayama,
  Matsuyama, Utsunomiya, Naha: 出典：政府統計の総合窓口(e-Stat)（https://www.e-stat.go.jp/）,
  2020 census small areas, merged into towns (e-Stat terms of use, compatible
  with CC BY 4.0).
- Oslo: Kartverket, grunnkretser (Geonorge), CC BY 4.0; grouped into delbydeler
  with Oslo kommune's key (licence not stated by the publisher).
- Ottawa: Ottawa Neighbourhood Study, Neighbourhood Boundaries Gen 3. Contains
  information licensed under the Open Government Licence – City of Ottawa.
- Palermo: Comune di Palermo, perimetrazione quartieri storici, CC BY 4.0 IT.
- Melbourne, Perth, Sydney: Based on Australian Bureau of Statistics data,
  Suburbs and Localities (ASGS 2021), CC BY 4.0.
- Poznań: Miasto Poznań, serwis poznan.pl, osiedla (free reuse naming the
  source).
- Prague: datový podklad © IPR Praha, městské části, CC BY 4.0.
- Reims: IGN, Contours... IRIS®, grouped into quartiers, Licence Ouverte / Open Licence
  version 2.0.
- Rennes: Rennes Métropole, périmètres des 45 sous-quartiers de Rennes, Licence ODbL 1.0.
- Riga: Rīgas valstspilsētas pašvaldība (data.gov.lv), Rīgas apkaimes, Creative
  Commons Attribution 4.0.
- Rome: Roma Capitale, suddivisioni toponomastiche (licence not stated by the
  publisher).
- Rotterdam: CBS en Kadaster, Wijken en buurten 2025 (PDOK), CC0.
- Rouen: IGN, Contours... IRIS®, grouped into quartiers, Licence Ouverte / Open Licence
  version 2.0.
- Saint-Étienne: Ville de Saint-Étienne, Saint-Etienne Métropole, quartiers (flux de
  données géographiques ouvertes), Licence Ouverte / Open Licence version 2.0.
- San Francisco: DataSF, City and County of San Francisco, SF Find Neighborhoods,
  Public Domain U.S. Government.
- San Sebastián: © Donostiako Udala - Ayuntamiento de Donostia / San Sebastián, Donostiako
  auzoak (licence not stated by the publisher).
- Seattle: City of Seattle, Office of Planning and Community Development, Neighborhood
  Map Atlas Neighborhoods, PDDL.
- Seoul: 서울특별시 (Seoul Open Data Plaza, OA-22160), administrative dong
  boundaries, 공공누리 1유형 (KOGL Type 1).
- Seville: Fuente: Gerencia de Urbanismo (IDE.Sevilla), barrios, Reconocimiento 4.0
  Internacional (CC BY 4.0).
- Singapore: Contains information from the Urban Redevelopment Authority's
  planning area boundaries (dataset d_4765db0e87b9c86336792efe8a1f7a66) accessed
  at each build from data.gov.sg, which is made available under the terms of the
  Singapore Open Data Licence version 1.0.
- Sofia: ОП „Софияплан“, квартали (licence not stated by the publisher).
- Strasbourg: Eurométropole de Strasbourg, découpage de la ville de Strasbourg en 28
  quartiers, Licence Ouverte (Etalab).
- São Paulo: Prefeitura de São Paulo, GeoSampa, distritos municipais, CC BY-SA
  4.0.
- Tel Aviv: Tel Aviv-Yafo Municipality open data, neighbourhoods (free to share
  and adapt with credit).
- The Hague: Gemeente Den Haag, wijken, CC0 1.0.
- Thessaloníki: Δήμος Θεσσαλονίκης, δημοτικές κοινότητες (the municipality's open
  licence).
- Toronto: City of Toronto, Neighbourhoods. Contains information licensed under
  the Open Government Licence – Toronto.
- Toulon: Métropole Toulon Provence Méditerranée, comités d'intérêt local of the Mairie
  de Toulon (licence not stated by the publisher).
- Tours: Ville de Tours, quartiers (data.tours-metropole.fr), Licence Ouverte v2.0
  (Etalab).
- Turin: Comune di Torino, zone statistiche, CC BY 4.0.
- Utrecht: Gemeente Utrecht, buurten (Gis Buurt), CC-0 (1.0).
- Valencia: Fuente de los datos: Ajuntament de València – Dades Obertes, barris,
  CC BY 4.0.
- Vancouver: City of Vancouver, local area boundary. Contains information
  licensed under the Open Government Licence – Vancouver.
- Versailles: Communauté d'Agglomération Versailles Grand Parc, quartiers municipaux
  de Versailles, Licence Ouverte/Open License Version 2.0.
- Vienna: Datenquelle: Stadt Wien – data.wien.gv.at, Bezirksgrenzen, CC BY 4.0.
- Villeurbanne: Métropole de Lyon, quartiers des communes de la Métropole de Lyon
  (data.grandlyon.com), Licence Ouverte / Open Licence version 2.0.
- Vilnius: Vilniaus miesto savivaldybė, seniūnijos (licence not stated by the
  publisher).
- Washington DC: DC Office of Planning (https://planning.dc.gov/), Neighborhood
  Clusters, CC BY 4.0.
- Wrocław: Gmina Wrocław, System Informacji Przestrzennej Wrocławia (geoportal.wroclaw.pl),
  granice osiedli ("Warunki wykorzystania i przetwarzania: brak ograniczeń").
- Zagreb: Grad Zagreb, mjesni odbori, Otvorena dozvola (the source and date of
  last change named).
- Zurich: Stadt Zürich, statistische Quartiere, CC0.

**City names and points (`survey-candidates.json`)**
- GeoNames (geonames.org), CC BY 4.0.
- French communes of 50,000 and more: Etalab geo API (communes, populations,
  town halls), Licence Ouverte 2.0.

Every key is the rounded coordinate of a public area, and every area is
named by its city, a district or a public street or square. Venue names are the trading names
the city registers publish; nothing about a person beyond that.

## Licence

The tiles include OpenStreetMap data, so the tile set is published under the [Open Database License](https://opendatacommons.org/licenses/odbl/1-0/), with each source credited above. The code has no licence, so all rights to it are reserved.
