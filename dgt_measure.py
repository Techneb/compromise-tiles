import sys,pickle,os,statistics as st
R=os.environ.get('REPO','/private/tmp/claude-501/s/642989074307/scratchpad/heights-eu'); sys.path.insert(0,R); os.chdir(R)
from builder import patch,extract
from builder.cells import padded
import make_tiles as mt
import builder.buildings_table as bt
mode=sys.argv[1]
SP={'dk':('denmark',(55.60,12.44,55.79,12.75),{'Rådhuspladsen':(55.676,12.569),'Vesterbro':(55.668,12.552),'Nørrebro':(55.690,12.551),'Amagerbro':(55.662,12.603),'Frederiksberg':(55.678,12.532),'Valby':(55.661,12.516),'Gentofte: Hellerup':(55.731,12.577),'Gentofte: Charlottenlund':(55.752,12.577),'Gentofte: Jægersborg':(55.757,12.532)}),
'rs':('serbia',(44.68,20.21,44.95,20.63),{'Vračar':(44.795,20.475),'Zemun':(44.843,20.411),'New Belgrade':(44.813,20.415),'Zvezdara':(44.803,20.505),'Banovo Brdo':(44.780,20.415),'Voždovac':(44.775,20.487),'Knez Mihailova (model)':(44.817,20.457)}),
'pt':('portugal',(38.60,-9.34,38.80,-9.08),{'Baixa':(38.711,-9.137),'Bairro Alto':(38.713,-9.145),'Avenidas Novas':(38.737,-9.146),'Parque das Nações':(38.768,-9.096),'Benfica':(38.751,-9.202),'Alcântara':(38.704,-9.175),'Almada: Cacilhas':(38.687,-9.149),'Almada: centro':(38.679,-9.158),'Oeiras: centro':(38.692,-9.311),'Oeiras: Algés':(38.702,-9.231)})}
country,box,spots=SP[mode]
extract._osm=extract.OSM(os.environ.get('PBF') or f'/private/tmp/claude-501/s/642989074307/scratchpad/eu-metro-work/extracts/{country}-latest.osm.pbf',box)
if mode!='pt':
    rows=pickle.load(open('/private/tmp/claude-501/s/642989074307/scratchpad/eu-metro-work/hz/'+{'dk':'cph','rs':'bg'}[mode]+'.pkl','rb'))
    import json
    xy=[json.loads(r[0]) for r in rows]
    def corner(g):
        c=g['coordinates']
        while isinstance(c[0][0],list): c=c[0] if not isinstance(c[0][0][0],list) else [p for q in c for p in q]
        return min(p[1] for p in c),min(p[0] for p in c)
    cs=[corner(g) for g in xy]
    patch(overture_buildings=lambda r,footprints=False:[rows[i] for i,(a,o) in enumerate(cs) if r[0]<=a<=r[2] and r[1]<=o<=r[3]])
key=bt.outline_key
for n,(la,lo) in spots.items():
    c=mt.cells_in(la,lo,la,lo)[0]; cells=mt.cells_in(c.lat-.002,c.lon-.002,c.lat+.002,c.lon+.002); rect=padded(mt.union(cells),mt.BUILDING_PAD)
    src=mt.building_source(c); row=next((b for b in bt.CITY_BUILDINGS if b['city']==src),None)
    osm=mt.osm_buildings(rect,True); new=mt.unique(mt.FETCH_BUILDINGS[src](rect))
    if mode=='dk' and src=='Copenhagen':
        seen={}; orig=bt.overture_heights
        patch(overture_heights=lambda r:[]); old=mt.unique(mt.FETCH_BUILDINGS[src](rect)); patch(overture_heights=orig)
    else: old=mt.unique([{k:v for k,v in b.items()} for b in osm])
    if not (row and row['combine']): print(n,src,len(new),sum(not b.get('guessed') for b in new)); continue
    u=mt.union(cells); mid=lambda b:(sum(p['latitude'] for p in b['outline'])/len(b['outline']),sum(p['longitude'] for p in b['outline'])/len(b['outline'])); ins=lambda b:u[0]<=mid(b)[0]<=u[2] and u[1]<=mid(b)[1]<=u[3]
    O={key(b):b for b in old if ins(b)}; N={key(b):b for b in new if ins(b)}
    had=[k for k in O if not O[k].get('guessed')]; has=[k for k in N if not N[k].get('guessed')]
    lost=[k for k in had if k not in N or N[k].get('guessed')]
    tag={key(b):b for b in osm if b.get('tagged')}
    ch=[(O[k]['height'],N[k]['height'],tag.get(k,{}).get('tagged')) for k in had if k in N and N[k]['height']!=O[k]['height']]
    g=[N[k]['height'] for k in has if k not in had]
    print(n,'|',src,'| buildings',len(O),'with height',len(had),f'{len(had)/len(O):.0%}','->',len(has),f'{len(has)/len(N):.0%}','| lost',len(lost),'| changed',len(ch),{t:sum(x[2]==t for x in ch) for t in{x[2] for x in ch}},'median |diff|',round(st.median(abs(a-b) for a,b,_ in ch),1) if ch else '-','max',max((abs(a-b),a,b,t) for a,b,t in ch) if ch else '','| new median',round(st.median(g),1) if g else '-','max',max(g) if g else '-',flush=True)
