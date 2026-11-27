#!/usr/bin/env python3
"""Fabrique limites.bin (carte hors ligne des limitations de vitesse) depuis routes.osm.pbf.

Format (petit-boutiste) :
  en-tete 64 octets : 'LIMV', version=1, lat0, lon0 (micro-degres), cellule (micro-degres),
                      nlat, nlon, nseg, puis zeros
  index : (nlat*nlon + 1) x uint32 = premier troncon de chaque cellule (sommes cumulees)
  troncons : 10 octets = 4 x int16 (lat1, lon1, lat2, lon2 en micro-degres relatifs a l'origine
             de la cellule) + uint8 limite sens aller + uint8 limite sens retour (0 = inconnue)
Chaque troncon (<= DECOUPE degre) est range dans la cellule de son milieu : une recherche dans les
3x3 cellules autour de la position trouve tout ce qui est a moins de ~250 m.
"""
import sys, struct, math, re, time
import osmium

CELLULE = 5000            # 0,005 degre (~550 m x 370 m)
DECOUPE = 0.003           # longueur max d'un troncon (degre)
TOLERANCE = 2.0           # simplification de la geometrie (m)

def kmh(v):
    """Valeur OSM -> km/h (0 = inconnue). Memes regles que l'appli (ServiceLimite.interpreter)."""
    if not v: return 0
    b = v.strip().lower().split(';')[0].strip()
    if b.startswith('fr:'): b = b[3:]
    regles = {'urban': 50, 'rural': 80, 'motorway': 130, 'zone30': 30, '30': 30, 'zone20': 20,
              'living_street': 20, 'walk': 10}
    if b in regles and not b.isdigit(): return regles[b]
    m = re.match(r'^(\d+)\s*(mph)?$', b)
    if not m: return 0
    n = int(m.group(1))
    return round(n * 1.609) if m.group(2) else n

def limites(t):
    """(sens aller, sens retour) pour les etiquettes d'une route."""
    g = kmh(t.get('maxspeed'))
    f = kmh(t.get('maxspeed:forward')) or g
    r = kmh(t.get('maxspeed:backward')) or g
    if not f or not r:     # limitation implicite (zone, type de route)
        imp = (kmh(t.get('zone:maxspeed')) or kmh(t.get('maxspeed:type'))
               or kmh(t.get('source:maxspeed')))
        if not imp:
            imp = {'motorway': 130, 'living_street': 20, 'residential': 50}.get(t.get('highway', ''), 0)
        f = f or imp; r = r or imp
    return min(f, 255), min(r, 255)

def simplifier(pts):
    """Douglas-Peucker en projection locale (m)."""
    if len(pts) < 3: return pts
    k = math.cos(math.radians(pts[0][0])) * 111320
    xy = [((lo - pts[0][1]) * k, (la - pts[0][0]) * 110540) for la, lo in pts]
    garde = [False] * len(pts); garde[0] = garde[-1] = True
    pile = [(0, len(pts) - 1)]
    while pile:
        a, b = pile.pop()
        ax, ay = xy[a]; bx, by = xy[b]; dx, dy = bx - ax, by - ay; l = math.hypot(dx, dy) or 1e-9
        imax, dmax = -1, 0
        for i in range(a + 1, b):
            d = abs(dy * (xy[i][0] - ax) - dx * (xy[i][1] - ay)) / l
            if d > dmax: imax, dmax = i, d
        if dmax > TOLERANCE:
            garde[imax] = True; pile += [(a, imax), (imax, b)]
    return [p for p, g in zip(pts, garde) if g]

class Lecteur(osmium.SimpleHandler):
    def __init__(s):
        super().__init__(); s.troncons = []; s.routes = 0; s.connues = 0
    def way(s, w):
        t = {x.k: x.v for x in w.tags}
        try:
            pts = [(n.lat, n.lon) for n in w.nodes]
        except osmium.InvalidLocationError:
            return
        if len(pts) < 2: return
        f, r = limites(t)
        sens = t.get('oneway', 'no')
        if sens == '-1': pts.reverse(); r = f
        elif sens in ('yes', 'true', '1') or t.get('highway') == 'motorway' or t.get('junction') == 'roundabout':
            r = f
        s.routes += 1; s.connues += bool(f)
        pts = simplifier(pts)
        for (la1, lo1), (la2, lo2) in zip(pts, pts[1:]):
            n = max(1, math.ceil(max(abs(la2 - la1), abs(lo2 - lo1)) / DECOUPE))
            for i in range(n):
                a = (la1 + (la2 - la1) * i / n, lo1 + (lo2 - lo1) * i / n)
                b = (la1 + (la2 - la1) * (i + 1) / n, lo1 + (lo2 - lo1) * (i + 1) / n)
                s.troncons.append((round(a[0] * 1e6), round(a[1] * 1e6), round(b[0] * 1e6), round(b[1] * 1e6), f, r))

def main(src, dst):
    t0 = time.time()
    h = Lecteur()
    h.apply_file(src, locations=True, idx='flex_mem')
    T = h.troncons
    print('routes : %d (limitation connue : %d %%) | troncons : %d | %.0f s'
          % (h.routes, 100 * h.connues // max(h.routes, 1), len(T), time.time() - t0))
    lat0 = (min(min(x[0], x[2]) for x in T) // CELLULE - 1) * CELLULE
    lon0 = (min(min(x[1], x[3]) for x in T) // CELLULE - 1) * CELLULE
    nlat = (max(max(x[0], x[2]) for x in T) - lat0) // CELLULE + 2
    nlon = (max(max(x[1], x[3]) for x in T) - lon0) // CELLULE + 2
    def cellule(x):
        return ((x[0] + x[2]) // 2 - lat0) // CELLULE, ((x[1] + x[3]) // 2 - lon0) // CELLULE
    T.sort(key=lambda x: (lambda c: c[0] * nlon + c[1])(cellule(x)))
    index = [0] * (nlat * nlon + 1)
    for x in T:
        a, o = cellule(x); index[a * nlon + o + 1] += 1
    for i in range(1, len(index)): index[i] += index[i - 1]
    with open(dst, 'wb') as f:
        f.write(struct.pack('<4s7i', b'LIMV', 1, lat0, lon0, CELLULE, nlat, nlon, len(T)).ljust(64, b'\0'))
        f.write(struct.pack('<%dI' % len(index), *index))
        buf = bytearray()
        for x in T:
            a, o = cellule(x); la, lo = lat0 + a * CELLULE, lon0 + o * CELLULE
            buf += struct.pack('<4h2B', x[0] - la, x[1] - lo, x[2] - la, x[3] - lo, x[4], x[5])
        f.write(buf)
    print('%s : %d x %d cellules, %.1f Mo' % (dst, nlat, nlon, (64 + 4 * len(index) + 10 * len(T)) / 1048576))

if __name__ == '__main__':
    main(sys.argv[1], sys.argv[2])
