# Cartes des limitations de vitesse (France)

Cartes compactes des limitations de vitesse, une par région, fabriquées automatiquement
chaque mois à partir d'OpenStreetMap et publiées dans la release
[`cartes`](../../releases/tag/cartes). Utilisées par l'appli Android « Limite Compteur ».

- `generer.py` : routes OpenStreetMap → fichier `limites_<region>.bin` (format décrit en tête du fichier)
- `fabriquer.sh` : télécharge chaque région (Geofabrik), filtre les routes, fabrique les cartes et `cartes.json`
- `.github/workflows/cartes.yml` : le robot mensuel (lançable aussi à la main)

## Licence des données
Données © les contributeurs d'OpenStreetMap, disponibles sous la licence
[Open Database License (ODbL)](https://www.openstreetmap.org/copyright).
Les cartes publiées ici sont une base de données dérivée, elle aussi sous ODbL.
