# UrbanKintsugi

Regrouper par bâtiment des images issues de plusieurs vidéos, puis préparer la reconstruction 3D.

## État
| Étape | État |
|---|---|
| Manifeste des sources et licences | fait |
| Extraction (ffmpeg, cache) et import d'images | fait |
| Images similaires (MegaLoc) | fait |
| Vérification géométrique (ALIKED, LightGlue) avec cache | fait |
| Groupes par lumière (CLIP) et par lieu | fait |
| Images denses d'un groupe pour Postshot | fait |
| Suivi des essais (MLflow) | fait |
| Poses COLMAP et score d'alignement | fait |
| Entraînement automatique (moteur open source) | à faire |

## Utilisation
    pip install -e ".[dev,vpr]"   # PyTorch CUDA et LightGlue à installer à part
    urbankintsugi                                  # ou : python -m urbankintsugi.import_frames
    python -m urbankintsugi.retrieval
    python -m urbankintsugi.verify
    python -m urbankintsugi.regroup
    python -m urbankintsugi.densify jour_06 --src CHEMIN_DES_ORIGINAUX
    python -m urbankintsugi.poses data/groups_light/jour_06

Densification et poses en une commande :

    python -m urbankintsugi.pipeline jour_06 --src CHEMIN_DES_ORIGINAUX --match voisins
    mlflow ui --backend-store-uri sqlite:///mlflow.db

Les vidéos et les images ne sont jamais versionnées dans Git.
