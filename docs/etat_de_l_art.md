# État de l'art : reconstruction 3D urbaine à partir de vidéos web

Décembre 2026. Synthèse de deux recherches faites avec Perplexity, en partie vérifiées ensuite sur
les dépôts des projets. Ce n'est pas une revue exhaustive.

## Problèmes ouverts dans ce projet

1. Des vidéos différentes restent à peine reliées.
2. Le placement des caméras varie d'un essai à l'autre.
3. Zooms, couleurs, heures et saisons différentes.
4. Bâtiments répétitifs ou symétriques.
5. Zones jamais filmées.
6. Assembler plusieurs quartiers et les montrer sur le web.

## Pistes vérifiées

| Piste | Problèmes visés | Ce qui est vérifié | Ce qui ne l'est pas |
|---|---|---|---|
| [GLUEMAP](https://github.com/colmap/gluemap) (CVPR 2026) | 1, 2, 4 | SfM global aidé par des réseaux, avec filtre Doppelgangers++ ; code BSD | Windows (seules des consignes Ubuntu/Debian sont données), mémoire GPU, licences des poids |
| [VGGT](https://github.com/facebookresearch/vggt) | 1 | Export au format COLMAP ; seul le modèle `VGGT-1B-Commercial` permet un usage commercial (hors militaire) | Nombre d'images possible sur 12 Go |
| [WildGaussians](https://github.com/jkulhanek/wild-gaussians) | 3 | Gère les changements d'apparence ; suit les licences de 3DGS et Mip-Splatting ; CUDA 11.8 | Windows, mémoire GPU |
| Mode global de COLMAP (ex-GLOMAP) | 2 | **Essayé ici** : plus rapide, mais rendu raté sur un ensemble de 4 vidéos | |

## Pistes non vérifiées

- **Grande échelle (6) :** VastGaussian, CityGaussian, Hierarchical 3DGS, Octree-GS
  ([survey](https://arxiv.org/html/2407.17418)).
- **Zones jamais filmées (5) :** Difix3D+, GenFusion, ReconFusion. Ces méthodes inventent des
  détails : les zones générées doivent être signalées.
- **Alternatives SfM (1) :** MASt3R-SfM, MapAnything, π³.

## Évaluation

Le PSNR et le SSIM actuels sont mesurés sur des images proches de celles d'entraînement. Une mesure
plus sévère consiste à **retirer une vidéo entière** de l'entraînement et à la comparer au rendu.
Elle suppose que les poses de cette vidéo soient fiables.

## Droit

Non vérifié, et ceci n'est pas un avis juridique. Garder pour chaque vidéo l'URL, l'auteur, la
licence et la date, et vérifier qu'elle autorise la réutilisation avant de publier un rendu.
