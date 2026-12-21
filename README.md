# UrbanKintsugi

Regrouper par bâtiment des images issues de plusieurs vidéos, puis préparer la reconstruction 3D.

## État
| Étape | État |
|---|---|
| Manifeste des sources et licences | fait |
| Extraction d'images nettes | fait |
| Regroupement par graphe de correspondances | fait (prend des paires en entrée) |
| Recherche d'images similaires (MegaLoc) | à faire |
| Appariement et poses (ALIKED, LightGlue, COLMAP) | à faire |
| Export Postshot / RealityScan | à faire |
| MLflow, réentraînement (CT) | à faire |

## Utilisation
    pip install -e ".[dev]"
    # placer les vidéos dans data/raw/ et les déclarer dans sources.yaml
    urbankintsugi
    pytest -q

Les vidéos ne sont jamais versionnées dans Git.
