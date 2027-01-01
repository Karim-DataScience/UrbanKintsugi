# Essais : ALIKED + LightGlue, et photos de référence

Décembre 2026, RTX 5070 Ti portable (12 Go). PSNR et SSIM : une image sur huit mise de côté.
Deux modèles ne se comparent en PSNR que s'ils partent des mêmes images.

## Atlantis, 179 images : seule la méthode change

| Correspondances | Images placées | Points 3D | Erreur | PSNR | SSIM |
|---|---|---|---|---|---|
| SIFT (`atlantis_propre`, essai antérieur, voir README) | 179 | non noté | non noté | 23,05 | 0,831 |
| ALIKED + LightGlue (`--traits aliked`) | 179/179 | 21 350 | 0,94 px | 24,98 | 0,870 |

Poses : 42 min (15 931 paires). Entraînement : 15 min.
**Le rendu ALIKED n'a pas encore été comparé à l'œil.**

## Groupe `jour_33`

| Correspondances | Images placées | Vidéos | Points 3D | Erreur | PSNR | SSIM |
|---|---|---|---|---|---|---|
| SIFT | 46/69 | 2 | 32 589 | 0,33 px | 25,74 | 0,859 |
| ALIKED | 69/69 | 5 | 19 016 | 0,86 px | 24,85 | 0,826 |
| ALIKED + références | 93/112 | 5 | 19 597 | 0,86 px | 20,51 à 20,96 | 0,682 à 0,689 |

Les images de contrôle diffèrent d'une ligne à l'autre. À l'œil, `atlantis_propre` (179 images)
reste meilleur que les modèles ALIKED de `jour_33`.

## Downtown, 112 images

| | SIFT (`batiment_2`) | ALIKED |
|---|---|---|
| Images placées | 106 | 112/112 |
| `dubai_02` : points vus par une autre vidéo | 0,2 % | 9,2 % |
| `dubai_05` | 2,9 % | 13,8 % |
| `dubai_11` | 3,2 % | 11,9 % |
| Points communs `dubai_02` / `dubai_05` | 67 à 75 | 1 267 |
| Points communs `dubai_05` / `dubai_11` | 295 | 118 |
| PSNR / SSIM | 27,28 / 0,872 | 27,07 / 0,845 |

Erreur 1,00 px, 28 217 points, poses 13 min. `dubai_01` (3 images) apparaît aussi. Les vidéos sont
mieux reliées, mais faiblement : `dubai_02` reste sous le seuil de 10 %. Les images de contrôle
diffèrent, et **le rendu n'a pas encore été comparé à l'œil**.

## Photos extérieures

- 7 photos Pexels : aucune placée avec SIFT dans les essais faits (une seule testée à part).
- Wikimedia Commons (15 après tri) et Mapillary (28) : aucune placée avec SIFT.
- ALIKED + LightGlue sur les mêmes images : 5 références dépassent 80 correspondances (maximum 323).
- Avec `--traits aliked` : 24 références placées, mais plus de brouillard et de traînées dans le
  rendu. **Elles sont écartées du modèle final.**

## Noms automatiques

`nommer` (CLIP) a nommé 252 groupes sur 318, dont 101 « Ain Dubai » : ces noms ne sont pas fiables.

## Non vérifié

Rendus ALIKED à 179 images et sur Downtown à l'œil ; variation d'un entraînement à l'autre (0,45 dB observé une fois).
