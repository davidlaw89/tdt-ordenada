"""Une las guías de programación (TDTChannels + epgshare01 España y Portugal), asigna a cada canal
de la lista su identificador de guía y genera guia.xml.gz solo con los canales de la lista.
Uso: python3 epg.py lista_entrada.m3u8 lista_salida.m3u8 guia.xml.gz URL_GUIA epg_tdt.xml.gz epg_es.xml.gz epg_pt.xml.gz"""
import gzip, re, sys, unicodedata
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone

src, dst, guia, url_guia = sys.argv[1:5]
fuentes = sys.argv[5:8]   # orden de preferencia: TDT, España, Portugal

def norm(n):
    n = unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower()
    n = re.sub(r'\(.*?\)|\[.*?\]', ' ', n)
    n = re.sub(r'\.(es|pt|tv)$', '', n)
    n = re.sub(r'\b(hd|sd|tv|television|internacional|espana|spain|portugal|canal)\b', ' ', n)
    return re.sub(r'[^a-z0-9]', '', n)

ahora = datetime.now(timezone.utc)
desde, hasta = ahora - timedelta(hours=6), ahora + timedelta(days=3)
def fecha(s):
    try: return datetime.strptime(s[:20].strip(), '%Y%m%d%H%M%S %z')
    except Exception: return None

canales, programas, indices = [], [], []   # por fuente
for f in fuentes:
    ch, pr, idx = {}, {}, {}
    for _, el in ET.iterparse(gzip.open(f), events=('end',)):
        if el.tag == 'channel':
            cid = el.get('id'); ch[cid] = el
            for k in [cid] + [d.text or '' for d in el.findall('display-name')]:
                idx.setdefault(norm(k), cid)
        elif el.tag == 'programme':
            ini, fin = fecha(el.get('start', '')), fecha(el.get('stop', ''))
            if ini and fin and fin > desde and ini < hasta:
                pr.setdefault(el.get('channel'), []).append(el)
            else:
                el.clear()
    canales.append(ch); programas.append(pr); indices.append(idx)

lines = open(src, encoding='utf-8').read().split('\n')
usados, asignados = {}, 0
for i, l in enumerate(lines):
    if not l.startswith('#EXTINF'): continue
    if l.startswith('#EXTINF') and i == 0: continue
    grupo = (re.search(r'group-title="([^"]*)"', l) or [None, ''])[1]
    nombre = l.rsplit(',', 1)[1]
    tid = (re.search(r'tvg-id="([^"]*)"', l) or [None, ''])[1]
    orden = [2] if grupo == 'Portugal' else [0, 1]
    elegido = None
    for k in orden:                       # 1) el id ya coincide con la guía
        if tid in canales[k] and tid in programas[k]: elegido = (k, tid); break
    if not elegido:                       # 2) buscar por nombre
        n = norm(nombre)
        for k in orden:
            cid = indices[k].get(n)
            if n and cid and cid in programas[k]: elegido = (k, cid); break
    if not elegido: continue
    k, cid = elegido
    nuevo = cid   # los ids no chocan: TDT acaba en .TV, España en .es y Portugal en .pt
    usados[nuevo] = (k, cid); asignados += 1
    if 'tvg-id="' in l: l = re.sub(r'tvg-id="[^"]*"', f'tvg-id="{nuevo}"', l)
    else: l = l.replace('#EXTINF:-1 ', f'#EXTINF:-1 tvg-id="{nuevo}" ', 1)
    lines[i] = l

lines[0] = f'#EXTM3U url-tvg="{url_guia}" x-tvg-url="{url_guia}"'
open(dst, 'w', encoding='utf-8').write('\n'.join(lines))

tv = ET.Element('tv', {'generator-info-name': 'tdt-ordenada'})
for nuevo, (k, cid) in usados.items():
    c = ET.SubElement(tv, 'channel', {'id': nuevo})
    dn = canales[k][cid].find('display-name')
    ET.SubElement(c, 'display-name').text = dn.text if dn is not None else cid
for nuevo, (k, cid) in usados.items():
    for p in programas[k].get(cid, []):
        p.set('channel', nuevo)
        for sub in list(p):
            if sub.tag not in ('title', 'sub-title', 'desc', 'category', 'episode-num'): p.remove(sub)
        tv.append(p)
with gzip.open(guia, 'wb') as g:
    ET.ElementTree(tv).write(g, encoding='utf-8', xml_declaration=True)
print(f'canales con guía: {asignados} (ids distintos: {len(usados)})')
