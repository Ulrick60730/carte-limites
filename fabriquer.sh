#!/bin/bash
# Fabrique une carte des limitations par region (+ cartes.json) dans ./sortie
# Utilise par le robot GitHub Actions (et utilisable sur un PC Linux / WSL).
set -u
mkdir -p sortie travail
T=motorway,motorway_link,trunk,trunk_link,primary,primary_link,secondary,secondary_link,tertiary,tertiary_link,unclassified,residential,living_street,road
DATE=$(date -u +%Y-%m-%d)
echo "{\"date\": \"$DATE\", \"regions\": [" > sortie/cartes.json
: > sortie/radars.txt
premier=1
while read -r id nom; do
  [ -z "$id" ] && continue
  echo "== $id"
  if ! wget -q -O travail/r.osm.pbf "https://download.geofabrik.de/europe/france/$id-latest.osm.pbf"; then echo "  ECHEC telechargement"; continue; fi
  osmium tags-filter -O -o travail/radars.osm.pbf travail/r.osm.pbf n/highway=speed_camera && python3 radars.py travail/radars.osm.pbf sortie/radars.txt
  osmium tags-filter -O -o travail/routes.osm.pbf travail/r.osm.pbf w/highway=$T || continue
  python3 generer.py travail/routes.osm.pbf sortie/limites_$id.bin < /dev/null || continue
  taille=$(stat -c %s sortie/limites_$id.bin); sha=$(sha256sum sortie/limites_$id.bin | cut -d' ' -f1)
  [ $premier = 1 ] && premier=0 || echo "," >> sortie/cartes.json
  printf '{"id": "%s", "nom": "%s", "taille": %s, "sha256": "%s"}' "$id" "$nom" "$taille" "$sha" >> sortie/cartes.json
  rm -f travail/*.pbf
done < <(grep -v "^#" regions.txt)
sort -u -o sortie/radars.txt sortie/radars.txt                # regions voisines : doublons possibles
rt=$(stat -c %s sortie/radars.txt); rs=$(sha256sum sortie/radars.txt | cut -d' ' -f1)
printf '], "radars": {"taille": %s, "sha256": "%s", "nombre": %s' "$rt" "$rs" "$(wc -l < sortie/radars.txt)" >> sortie/cartes.json
echo "}}" >> sortie/cartes.json
python3 -c "import json; d=json.load(open('sortie/cartes.json')); print(len(d['regions']), 'regions,', sum(r['taille'] for r in d['regions'])//1048576, 'Mo')"
