import re, sys
src = open(sys.argv[1], encoding='utf-8').read().splitlines()
ent = []
for i, l in enumerate(src):
    if l.startswith('#EXTINF'):
        g = re.search(r'group-title="([^"]*)"', l).group(1)
        n = l.rsplit(',', 1)[1].strip()
        u = src[i+1].strip() if i+1 < len(src) else ''
        ent.append(dict(g=g, n=n, u=u, inf=l))
by = {}
for e in ent: by.setdefault(e['g'], []).append(e)

def pick(group, names=None, skip=()):
    """Devuelve canales de un grupo, sin duplicados ni 'GEO CAT' (solo Cataluña)."""
    out, seen = [], set()
    pool = by.get(group, [])
    if names:
        ordered = []
        for nm in names:
            ordered += [e for e in pool if e['n'] == nm]
        rest = [e for e in pool if e['n'] not in names]
        pool = ordered + rest
    for e in pool:
        n = e['n']
        if 'GEO CAT' in n or any(s.lower() in n.lower() for s in skip): continue
        key = re.sub(r'\s*GEO$', '', n)
        if key in seen: continue
        seen.add(key); out.append(e)
    return out

def find(group, name):
    return [e for e in by.get(group, []) if e['n'] == name][:1]

plan = []
# 1. Nacionales
nac = (find('Generalistas','La 1') + find('Generalistas','La 2') + find('Informativos','24h')
       + find('Deportivos','Teledeporte GEO') + find('Infantiles','Clan GEO') + find('Generalistas','TRECE')
       + find('Generalistas','El Toro TV') + find('Generalistas','BOM Cine'))
plan.append(('Nacionales', nac))
# 2. Andalucía (Sevilla primero)
and_first = ['Canal Sur Andalucía','Canal Sur 2 Accesible','Canal Sur Más Noticias','7TV Sevilla','101TV Sevilla',
             'PTV Sevilla','7TV Aljarafe','7TV Andalucía','Condavisión','101TV Sevilla Cofrade','Andalucía Cocina']
plan.append(('Andalucía', pick('Andalucía', and_first)))
# 3. Temáticos nacionales
rtve_tem = [e for e in pick('Eventuales') if 'RTVE' in e['n'] or e['n'] in ('¡HOLA! Play',)]
plan.append(('Series y cine RTVE', rtve_tem))
plan.append(('Noticias', [e for e in pick('Informativos', skip=('Radio','3CatInfo')) if e['n']!='24h']))
plan.append(('Deportes', [e for e in pick('Deportivos') if not e['n'].startswith('Teledeporte')] + pick('Deportivos Int.')))
plan.append(('Infantiles', [e for e in pick('Infantiles', skip=('Pequeradio',)) if not e['n'].startswith('Clan')]))
plan.append(('Música España', [e for e in pick('Musicales') if 'España' in e['n']]))
# 4. Otras comunidades, por interés
for g in ['C. de Madrid','Cataluña','C. Valenciana','Galicia','País Vasco','Canarias','Castilla-La Mancha',
          'Extremadura','R. de Murcia','Castilla y León','Cantabria','La Rioja','C. Foral de Navarra',
          'Illes Balears','P. de Asturias','Melilla']:
    if g in by: plan.append((g, pick(g, skip=('Ràdio','Radio '))))
# 5. Resto
plan.append(('Parlamento', [e for e in pick('Eventuales') if e['n'] in ('Canal Parlamento','Congreso de los Diputados','Senado')]))
plan.append(('Música internacional', [e for e in pick('Musicales') if 'España' not in e['n']]))
for g in ['Int. Europa','Int. América','Int. Asia','Int. África','Int. Otros','Religiosos']:
    plan.append((g.replace('Int.','Internacional'), pick(g)))

out = ['#EXTM3U url-tvg="https://www.tdtchannels.com/epg/TV.xml.gz" x-tvg-url="https://www.tdtchannels.com/epg/TV.xml.gz"']
ch = 0
for gname, lst in plan:
    for e in lst:
        ch += 1
        inf = re.sub(r'group-title="[^"]*"', f'group-title="{gname}"', e['inf'])
        inf = inf.replace('#EXTINF:-1 ', f'#EXTINF:-1 tvg-chno="{ch}" ', 1)
        out += [inf, e['u']]
    print(f'{gname}: {len(lst)}  -> ' + ', '.join(x["n"] for x in lst[:8]))
open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('total', ch)
