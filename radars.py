"""Extrait les radars (noeuds OpenStreetMap highway=speed_camera) d'un .osm.pbf et les AJOUTE au fichier
texte de sortie : une ligne "lat lon vitesse direction" (vitesse 0 = inconnue, direction en degres ou -1).
Usage : python3 radars.py region.osm.pbf sortie/radars.txt"""
import sys, osmium

def nombre(v):
    n = ''
    for c in (v or ''):
        if c.isdigit(): n += c
        elif n: break
    return int(n) if n else 0

class Lecteur(osmium.SimpleHandler):
    def __init__(self):
        super().__init__(); self.lignes = []
    def node(self, n):
        if n.tags.get('highway') != 'speed_camera' or not n.location.valid(): return
        v = nombre(n.tags.get('maxspeed'))
        d = n.tags.get('direction', '')
        dirn = nombre(d) if d[:1].isdigit() else -1
        self.lignes.append('%.6f %.6f %d %d' % (n.location.lat, n.location.lon, v if v <= 200 else 0, dirn % 360 if dirn >= 0 else -1))

l = Lecteur(); l.apply_file(sys.argv[1])
with open(sys.argv[2], 'a') as f:
    for x in l.lignes: f.write(x + '\n')
print('  radars :', len(l.lignes))
