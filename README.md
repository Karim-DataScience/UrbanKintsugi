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

## Premiers résultats

| Essai | Images alignées | Points 3D | Erreur |
|---|---|---|---|
| Atlantis The Palm, un groupe, 5 vidéos | 106 / 122 | 73 985 | 0,37 px |
| Atlantis The Palm, 4 groupes réunis | 198 / 210 | 71 202 | 0,37 px |

Sur le second essai, 19 caméras étaient placées très loin de la scène et abîmaient le rendu.
Après nettoyage (179 images, 57 929 points), le rendu Postshot est nettement meilleur.
Un bon taux d'alignement et une faible erreur ne garantissent donc pas un bon rendu.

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

Les mêmes étapes à la main : réunir dans un dossier les groupes qui montrent le même bâtiment (les noms changent à chaque
jeu de données) :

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

## Qualité et industrialisation

| Élément | État |
|---|---|
| Tests (pytest) et lint (ruff) à chaque push | en place |
| Construction de l'image Docker (extraction seule) en CI | en place |
| Suivi des essais (MLflow) | en place |
| Versionnement des données (DVC) | ébauche, jamais exécutée |
| Entraînement automatique avec Brush (open source) | première version |
| Déploiement continu et entraînement continu | à faire |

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
