"""Fusiona TDTChannels (TV + radio), iptv-org España y Free-TV en una sola lista ordenada.
Uso: python3 build.py tv.m3u8 radio.m3u8 iorg_es.m3u freetv.m3u8 iorg_pt.m3u iorg_py.m3u salida.m3u8"""
import re, sys, unicodedata

def load(path):
    lines = open(path, encoding='utf-8', errors='replace').read().splitlines()
    out, i = [], 0
    while i < len(lines):
        l = lines[i]
        if l.startswith('#EXTINF'):
            extra, j = [], i + 1
            while j < len(lines) and (lines[j].startswith('#') or not lines[j].strip()):
                if lines[j].startswith('#EXTVLCOPT'): extra.append(lines[j])
                j += 1
            u = lines[j].strip() if j < len(lines) else ''
            m = re.search(r'group-title="([^"]*)"', l)
            out.append(dict(g=m.group(1) if m else '', n=l.rsplit(',', 1)[1].strip(), u=u, inf=l, extra=extra))
            i = j + 1
        else:
            i += 1
    return out

def norm(n):
    n = re.sub(r'[ⓈⒼⓎ]', '', n)
    n = unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower()
    n = re.sub(r'\(.*?\)|\[.*?\]', ' ', n)
    n = re.sub(r'\b(hd|sd|tv|geo|cat|television|espana|spain)\b', ' ', n)
    return re.sub(r'[^a-z0-9]', '', n)

def clean(n):
    n = re.sub(r'\s*\(\d{3,4}[pi]\)', '', n)
    n = re.sub(r'\s*\[(Not 24/7|Geo-blocked)\]', '', n)
    n = re.sub(r'[ⓈⒼⓎ]', '', n)
    return re.sub(r'\s+', ' ', n).strip()

tv, radio, iorg, ftv, iorg_pt, iorg_py = (load(p) for p in sys.argv[1:7])
seen_n, seen_u = set(), set()

# Canales de pago: si aparecen en listas abiertas son retransmisiones no autorizadas, se descartan
PAGO = re.compile(r'^(AXN|AMC|Cartoon Network|Cinecanal|Comedy Central|Discovery|Disney|E!|ESPN|FX\b|HGTV|History Latin|Investigation Discovery|'
                  r'Lifetime|MTV Latin|Star (Channel|Comedy|Crime|Life|Movies)|Studio Universal|TCM|TNT|Tooncast|USA Network|Warner Channel|'
                  r'Sport TV|DAZN|Eurosport|Nickelodeon|SIC Mulher|SIC Radical|El Gourmet|Telemundo Internacional|Tigo Sports|MCM|Sundance)', re.I)

def take(entries, skip_names=(), by_name=True):
    res = []
    for e in entries:
        k = norm(e['n'])
        if 'GEO CAT' in e['n'] or not e['u'] or e['u'] in seen_u or (by_name and k and k in seen_n): continue
        if re.match(r'https?://\d+\.\d+\.\d+\.\d+', e['u']) or 'youtube.com' in e['u'] or 'youtu.be' in e['u']: continue
        if any(s.lower() in e['n'].lower() for s in skip_names): continue
        if PAGO.match(clean(e['n'])): continue
        seen_u.add(e['u']); seen_n.add(k); res.append(e)
    return res

def grp(src, g): return [e for e in src if e['g'] == g]
def named(src, g, names):
    pool = grp(src, g)
    return [e for nm in names for e in pool if e['n'] == nm] + [e for e in pool if e['n'] not in names]

# ---------- 1. TDTChannels TV (prioridad máxima) ----------
nac_names = [('Generalistas','La 1'),('Generalistas','La 2'),('Informativos','24h'),('Deportivos','Teledeporte GEO'),
             ('Infantiles','Clan GEO'),('Generalistas','TRECE'),('Generalistas','El Toro TV'),('Generalistas','BOM Cine')]
S = {}
S['Nacionales'] = take([e for g, n in nac_names for e in grp(tv, g) if e['n'] == n][:0] +
                       [next(e for e in grp(tv, g) if e['n'] == n) for g, n in nac_names if any(e['n'] == n for e in grp(tv, g))])
and_first = ['Canal Sur Andalucía','Canal Sur 2 Accesible','Canal Sur Más Noticias','7TV Sevilla','101TV Sevilla','PTV Sevilla',
             '7TV Aljarafe','7TV Andalucía','Condavisión','101TV Sevilla Cofrade','Andalucía Cocina']
S['Andalucía'] = take(named(tv, 'Andalucía', and_first))
S['Series y cine RTVE'] = take([e for e in grp(tv, 'Eventuales') if 'RTVE' in e['n'] or e['n'] == '¡HOLA! Play'])
S['Noticias'] = take(grp(tv, 'Informativos'), skip_names=('Radio', '3CatInfo'))
S['Deportes'] = take(grp(tv, 'Deportivos') + grp(tv, 'Deportivos Int.'))
S['Infantiles'] = take(grp(tv, 'Infantiles'), skip_names=('Pequeradio',))
S['Música España'] = take([e for e in grp(tv, 'Musicales') if 'España' in e['n']])
COMUNIDADES = ['C. de Madrid','Cataluña','C. Valenciana','Galicia','País Vasco','Canarias','Castilla-La Mancha','Extremadura',
               'R. de Murcia','Aragón','Castilla y León','Cantabria','La Rioja','C. Foral de Navarra','Illes Balears','P. de Asturias','Melilla']
for g in COMUNIDADES: S[g] = take(grp(tv, g), skip_names=('Ràdio', 'Radio '))
S['Parlamento'] = take([e for e in grp(tv, 'Eventuales') if e['n'] in ('Canal Parlamento','Congreso de los Diputados','Senado')])
S['Música internacional'] = take([e for e in grp(tv, 'Musicales') if 'España' not in e['n']])
for g in ['Int. Europa','Int. América','Int. Asia','Int. África','Int. Otros']:
    S[g.replace('Int.', 'Internacional')] = take(grp(tv, g))
S['Religiosos'] = take(grp(tv, 'Religiosos'))

# ---------- 2. iptv-org España + Free-TV España (solo lo que no está ya) ----------
def cat(g):
    t = set(g.split(';'))
    if 'Legislative' in t: return 'Parlamento'
    if 'Religious' in t: return 'Religiosos'
    if t & {'Kids', 'Animation'}: return 'Infantiles'
    if 'Sports' in t: return 'Deportes'
    if t & {'News', 'Business', 'Weather'}: return 'Noticias'
    if 'Music' in t: return 'Música España'
    if t & {'Movies', 'Series', 'Classic', 'Comedy'}: return 'Cine y series'
    if t & {'Documentary', 'Culture', 'Education', 'Outdoor', 'Science', 'Travel'}: return 'Documentales y cultura'
    if t & {'Entertainment', 'Family', 'Lifestyle', 'Cooking', 'Auto', 'Shop'}: return 'Entretenimiento'
    return 'Más canales España'
for k in ['Cine y series', 'Entretenimiento', 'Documentales y cultura', 'Más canales España', 'Privadas nacionales']: S.setdefault(k, [])
PRIVADAS = ['antena 3','cuatro','telecinco','la sexta','neox','mega','fdf','divinity','energy','be mad','atreseries','nova','trece']
REGION = [('Andalucía', ['canal sur','sevilla','malaga','cadiz','cordoba','granada','jaen','almeria','huelva','manilva','bailen','marbella','jerez']),
          ('C. de Madrid', ['telemadrid','la otra','madrid']),
          ('Cataluña', ['tv3','3/24','bon dia','sx3','el 33','esport3','catalunya','girona','lleida','mataro','penedes','reus','cardedeu','3cat','bdn']),
          ('C. Valenciana', ['a punt','mediterraneo','valencia','ribera','san vicente','bocairent','ventdelnord','alacanti','burriana']),
          ('Canarias', ['canaria','tenerife']), ('Galicia', ['galicia','tvg','galega']), ('País Vasco', ['etb','telebista']),
          ('Illes Balears', ['ib3']), ('Aragón', ['aragon']), ('R. de Murcia', ['murcia']), ('Extremadura', ['extremadura']),
          ('Castilla-La Mancha', ['cmm','guada','mancha'])]
def ascii_low(n): return unicodedata.normalize('NFKD', n).encode('ascii', 'ignore').decode().lower()
def destino(e, base):
    n = ascii_low(clean(e['n'])).replace('ⓢ','').strip()
    n0 = re.sub(r'[^a-z0-9 /]', '', re.sub(r'\(.*?\)', '', n)).strip()
    if n0 in PRIVADAS: return 'Privadas nacionales'
    if base in ('Más canales España', 'Noticias', 'Deportes', 'Infantiles'):
        for g, kws in REGION:
            if any(k in n for k in kws): return g
    return base
S.setdefault('Aragón', [])
for e in iorg + grp(ftv, 'Spain') + grp(ftv, 'News (ES)'):
    base = cat(e['g']) if e in iorg else ('Infantiles' if 'boing' in e['n'].lower() else 'Noticias' if any(x in e['n'] for x in ('euronews','Euronews','DW','CGTN','RT ','24h','3/24')) else 'Más canales España')
    S[destino(e, base)] += take([e])

# ---------- 3. Radio (TDTChannels) ----------
for g, nombre in [('Radio_Populares','Radio generalistas'),('Radio_Deportivas','Radio deportes'),('Radio_Musicales','Radio música'),
                  ('Radio_Andalucía','Radio Andalucía'),('Radio_Infantiles','Radio infantil')]:
    S[nombre] = take(grp(radio, g))

# ---------- 4. Free-TV internacional ----------
def primero(lista, claves):
    return sorted(lista, key=lambda e: next((i for i, k in enumerate(claves) if ascii_low(clean(e['n'])).startswith(k)), 99))
PT = ['rtp1','rtp 1','rtp2','rtp 2','rtp3','rtp noticias','sic','tvi','cnn portugal','porto canal','rtp memoria','rtp acores','rtp madeira','rtp africa','rtp mundo','artv']
S['Portugal'] = take(primero(grp(ftv, 'Portugal') + iorg_pt, PT), skip_names=('Mana ', 'Mana 2', 'Trailers'), by_name=False)
S['Portugal'] = [e for i, e in enumerate(S['Portugal']) if norm(e['n']) not in {norm(x['n']) for x in S['Portugal'][:i]}]
PY = ['snt','telefuturo','unicanal','trece','latele','paravision','gen','npy','abc','a24','paraguay tv','america paraguay','tv camara','senado']
S['Paraguay'] = take(primero(grp(ftv, 'Paraguay') + iorg_py, PY), by_name=False)
S['Paraguay'] = [e for i, e in enumerate(S['Paraguay']) if norm(e['n']) not in {norm(x['n']) for x in S['Paraguay'][:i]}]
LATAM = ['Argentina','Mexico','Chile','Venezuela','Peru','Costa Rica','Dominican Republic','Uruguay','Colombia','Ecuador','Bolivia','Cuba']
S['Internacional Latinoamérica'] = take([e for c in LATAM for e in grp(ftv, c)])
S['Internacional noticias'] = take(grp(ftv, 'News') + grp(ftv, 'Business'))
EUR = ['UK','Ireland','France','Germany','Andorra','Netherlands','Belgium','Switzerland','Austria']
S['Internacional Europa'] += take([e for c in EUR for e in grp(ftv, c)] + grp(ftv, 'Italy')[:60])

# Cadenas autonómicas principales al principio de su grupo
PRINCIPALES = ('telemadrid', 'la otra')
S['Privadas nacionales'].sort(key=lambda e: next((i for i, p in enumerate(PRIVADAS) if ascii_low(clean(e['n'])).startswith(p)), 99))
S['C. de Madrid'].sort(key=lambda e: 0 if any(k in ascii_low(e['n']) for k in PRINCIPALES) else 1)

ORDEN = (['Nacionales','Privadas nacionales','Andalucía','Series y cine RTVE','Cine y series','Entretenimiento','Documentales y cultura','Noticias','Deportes',
          'Infantiles','Música España','Más canales España'] + COMUNIDADES +
         ['Radio generalistas','Radio deportes','Radio música','Radio Andalucía','Radio infantil','Parlamento',
          'Portugal','Paraguay','Internacional Latinoamérica','Internacional noticias','Internacional Europa','Internacional América','Internacional Asia',
          'Internacional África','Internacional Otros','Música internacional','Religiosos'])
assert set(ORDEN) == set(S), set(S) ^ set(ORDEN)

out = ['#EXTM3U url-tvg="https://www.tdtchannels.com/epg/TV.xml.gz" x-tvg-url="https://www.tdtchannels.com/epg/TV.xml.gz"']
ch = 0
for g in ORDEN:
    for e in S[g]:
        ch += 1
        inf = e['inf']
        inf = re.sub(r'\s*tvg-chno="[^"]*"', '', inf)
        inf = re.sub(r'group-title="[^"]*"', f'group-title="{g}"', inf) if 'group-title=' in inf else inf.replace(',', f' group-title="{g}",', 1)
        inf = re.sub(r'^#EXTINF:-?\d+\s*', f'#EXTINF:-1 tvg-chno="{ch}" ', inf)
        inf = inf.rsplit(',', 1)[0] + ',' + clean(e['n'])
        out += [inf] + e['extra'] + [e['u']]
    print(f'{g}: {len(S[g])}')
open(sys.argv[7], 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('TOTAL', ch)
