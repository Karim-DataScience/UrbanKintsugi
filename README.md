# UrbanKintsugi

Rassembler, par bâtiment, des images issues de plusieurs vidéos pour que les plans de l'une
comblent les trous de l'autre, puis préparer une reconstruction 3D (Gaussian Splatting).

## Pipeline

```mermaid
flowchart LR
    A[Vidéos sources] --> B[Extraction<br/>ffmpeg]
    B --> C[Images similaires<br/>MegaLoc]
    C --> D[Vérification<br/>ALIKED + LightGlue]
    D --> E[Groupes par lieu et lumière<br/>Louvain + CLIP]
    E --> F[Doublons<br/>écartés]
    F --> G[Poses<br/>COLMAP]
    G --> H[Nettoyage<br/>des caméras aberrantes]
    H --> I[Entraînement<br/>Brush ou Postshot]
```

## Résultats

Rendus entraînés avec [Brush](https://github.com/ArthurBrussee/brush) sur une RTX 5070 Ti portable
(12 Go). PSNR et SSIM sont mesurés sur une image sur huit, mise de côté.

### Atlantis The Palm

![Atlantis The Palm](docs/images/atlantis.jpg)

### Downtown Dubai

![Downtown Dubai et Burj Khalifa](docs/images/downtown.jpg)

| Scène | Images | Vidéos | PSNR | SSIM | Splats | Entraînement |
|---|---|---|---|---|---|---|
| Atlantis The Palm | 179 | `dubai_02`, `dubai_10` | 23,05 | 0,831 | 0,47 M | 17,8 min |
| Downtown Dubai | 106 | `dubai_02`, `dubai_05`, `dubai_11` | 27,28 | 0,872 | 1,33 M | 33,1 min |

Les images mises de côté sont proches des trajectoires filmées : ces mesures ne disent rien des
angles jamais filmés, et ne se comparent pas d'une scène à l'autre.

### Ce que les essais ont montré

- **Les vidéos se complètent pour Atlantis**, dont les deux sources partagent des milliers de points 3D.
- **Pas pour Downtown** : les trois vidéos sont à peine reliées (au plus 3,2 % de points communs),
  le rendu repose surtout sur `dubai_02`.
- **Un bon taux d'alignement et une faible erreur ne garantissent pas un bon rendu** : 19 caméras
  mal placées avaient ruiné un modèle à 0,37 px d'erreur.
- **Le placement des caméras n'est pas stable** : sur les mêmes correspondances, trois essais ont
  donné 108, 63 et 65 caméras bien placées.
- **ALIKED + LightGlue** (`--traits aliked`) place des images que SIFT laisse de côté
  ([essais](docs/essais_aliked.md)).
- **Retirer les quasi-doublons** a fait passer un calcul de poses d'environ 86 à 26 minutes
  (de 210 à 137 images).

## Installation

    pip install -e ".[dev,vpr,track,sfm]"

FFmpeg doit être disponible. PyTorch (version CUDA), torchvision et
[LightGlue](https://github.com/cvg/LightGlue) s'installent à part.

## Utilisation

Décrire chaque vidéo dans `sources.yaml` (fichier, URL, auteur, licence), placer les vidéos
dans `data/raw`, puis (commandes PowerShell) :

    urbankintsugi
    python -m urbankintsugi.retrieval
    python -m urbankintsugi.verify
    python -m urbankintsugi.regroup --frames data\frames --verified data\retrieval\verified.csv --out data\groups_multi

En une seule commande (réunion des groupes, doublons, poses, nettoyage si nécessaire) :

    python -m urbankintsugi.site mon_site jour_01 jour_02

Avec `--retirer-mal-reliees`, le calcul est refait sans les vidéos mal reliées aux autres.

Le placement des caméras n'est pas stable : les mêmes images peuvent donner un bon modèle puis un
mauvais. `--essais 3` refait cette étape trois fois et garde le modèle qui a le plus de caméras
bien placées.

Les mêmes étapes à la main : réunir dans un dossier les groupes
qui montrent le même bâtiment (les noms changent à chaque jeu de données) :

    New-Item -ItemType Directory data\sites\mon_site -Force
    foreach ($g in "jour_01", "jour_02") { Copy-Item "data\groups_multi\$g\*.jpg" data\sites\mon_site }

Puis :

    python -m urbankintsugi.dedup data\sites\mon_site
    python -m urbankintsugi.poses data\sites\mon_site_uniques --out data\poses_multi
    python -m urbankintsugi.clean data\poses_multi\mon_site_uniques   # si "géométrie suspecte"

Le dossier à ouvrir dans Postshot est le modèle (`images` et `sparse`).

`--mapper global` est plus rapide mais a produit un mauvais rendu sur un essai à 4 vidéos.
`python -m urbankintsugi.diagnostic data\poses_multi\mon_site_uniques` montre quelles vidéos
sont mal reliées aux autres.

### Entraînement automatique avec Brush

Installer une fois [Brush](https://github.com/ArthurBrussee/brush) 0.3.0 (Windows) :

    New-Item -ItemType Directory tools\brush -Force
    Invoke-WebRequest https://github.com/ArthurBrussee/brush/releases/download/v0.3.0/brush-app-x86_64-pc-windows-msvc.zip -OutFile tools\brush.zip
    Expand-Archive tools\brush.zip -DestinationPath tools\brush -Force

Puis :

    python -m urbankintsugi.train data\poses_multi\mon_modele

Le fichier `.ply` est écrit dans `data\splats`. Le PSNR et le SSIM sont mesurés sur une image
sur huit, mise de côté, et enregistrés dans MLflow.

Pour des images déjà extraites d'une vidéo : `python -m urbankintsugi.import_frames`,
`densify` et `pipeline` (voir `--help`). Suivi des essais :

    mlflow ui --backend-store-uri sqlite:///mlflow.db

## Ajouter des photos

Les photos (JPG, PNG, HEIC) sont converties en `photo_<lot>_000000.jpg` et rejoignent les images
des vidéos. La focale est conservée, la position GPS est retirée, et l'auteur et la licence sont
notés dans `sources_photos.csv`.

    pip install -e ".[photos]"
    python -m urbankintsugi.import_photos data\photos\burj --lot burj-sol --auteur "Nom" --licence "CC-BY-4.0"
    python -m urbankintsugi.retrieval --frames data\frames --out data\retrieval_photos
    python -m urbankintsugi.verify --frames data\frames --pairs data\retrieval_photos\pairs.csv --out data\groups_verif_photos
    python -m urbankintsugi.regroup --frames data\frames --verified data\retrieval_photos\verified.csv --out data\groups_photos

La recherche garde les 5 voisins les plus proches de chaque image. En plus, une image de vidéo sur 5
(`--pas`) et chaque photo cherchent leur meilleur voisin (`--par-source`) dans chaque autre vidéo ou
lot. Avec 18 000 images, 3 voisins par source et toutes les images donnaient 758 000 paires à
vérifier : trop.

## Nommer les groupes et chercher des références

    python -m urbankintsugi.nommer --groups data\groups_photos
    python -m urbankintsugi.references atlantis
    $env:MAPILLARY_TOKEN = "..."
    python -m urbankintsugi.references atlantis --source mapillary

`nommer` propose un bâtiment de `buildings.yaml` pour chaque groupe (CLIP) : c'est à vérifier dans
`data\noms\noms.html`. `references` télécharge des photos dans `data\references`, avec auteur et
licence (`sources.csv`) et positions (`geo.csv`). Regarder les images, supprimer celles qui ne
montrent pas le bâtiment, puis les essayer avec un groupe :

    python -m urbankintsugi.site essai_ref jour_01 data\references\atlantis-wm --groups data\groups_photos

Les positions GPS des photos importées sont notées dans `data\geo\photos.csv`, hors de Git ; elles
ne restent pas dans les images. Le géoréférencement des modèles n'est pas encore fait.

## Images prises sous des angles très différents

Par défaut, COLMAP utilise SIFT. `--traits aliked` (pour `poses`, `site` et `pipeline`) calcule les
correspondances avec ALIKED + LightGlue et les écrit dans la base de COLMAP. Il faut PyTorch et
LightGlue, comme pour `verify`.

    python -m urbankintsugi.site mon_site jour_01 --groups data\groups_photos --traits aliked

## Dossiers de sortie

Une commande refuse un dossier de sortie qui contient ses entrées, ou des fichiers qu'elle n'a pas
produits. `poses` remplace toujours son propre résultat précédent : changer `--out` pour le garder.

## Qualité et industrialisation

| Élément | État |
|---|---|
| Tests (pytest) et lint (ruff) à chaque push | en place |
| Construction de l'image Docker (extraction seule) en CI | en place |
| Suivi des essais (MLflow) | en place |
| Versionnement des données (DVC) | ébauche, jamais exécutée |
| Entraînement automatique avec Brush (open source) | première version |
| Publication de l'image Docker à chaque version | en place, pas encore essayée |
| Entraînement continu | à faire |

Les pistes pour la suite sont dans [l'état de l'art](docs/etat_de_l_art.md).

## Limites connues

- La 3D ne couvre que ce qui a été filmé : les faces jamais vues restent vides ou floues.
- Des images dans le même groupe ne s'assemblent pas forcément dans le même modèle 3D.
- Les différences de couleur entre vidéos ne sont pas harmonisées par le pipeline
  (compensées en partie dans Postshot).
- Le seuil de détection des doublons n'est pas encore réglé sur des données réelles.

## Données et licences

Les vidéos et les images ne sont jamais versionnées dans Git. Chaque source doit être notée
dans `sources.yaml` avec son auteur et sa licence, à vérifier avant toute publication
d'un rendu.

## Intégration et livraison

- `ci.yml` : lint, tests et construction de l'image Docker à chaque push et pull request.
- `release.yml` : publie l'image Docker sur GitHub Container Registry pour chaque tag `v*`.

## Sources des images

| Vidéo | Auteur | Lien | Licence |
|---|---|---|---|
| `dubai_02` | à compléter | à compléter | à vérifier |
| `dubai_05` | à compléter | à compléter | à vérifier |
| `dubai_10` | à compléter | à compléter | à vérifier |
| `dubai_11` | à compléter | à compléter | à vérifier |
