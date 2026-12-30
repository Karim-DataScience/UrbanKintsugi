# Audit d'UrbanKintsugi (27 décembre 2026)

Preuves : **[reproduit]** essayé sur des données de test, **[code]** lu dans le code,
**[essais]** observé sur les données réelles, **[hypothèse]** non démontré.

## Suite donnée

Défauts 1, 2, 3, 7 et 8 corrigés et testés sur des données synthétiques. Leur effet sur les données
réelles, en particulier pour le 3, reste à mesurer. GLUEMAP essayé sans gain sur Downtown
([essai_gluemap.md](essai_gluemap.md)). Essais ALIKED et photos de référence :
[essais_aliked.md](essais_aliked.md).

## Points forts

- Chaîne complète, de la vidéo au rendu 3D, sur un seul PC (RTX 5070 Ti 12 Go) [essais].
- Deux scènes réussies : Atlantis (PSNR 23,05) et Downtown (27,28) [essais].
- Regroupement automatique par lieu et lumière, sans GPS ni annotation.
- Appariements mis en cache ; les images d'origine sont copiées, pas modifiées.
- Tests, lint, CI, suivi MLflow, entraînement en une commande.
- Briques open source (Postshot reste une option).

## Points faibles

- Les vidéos se complètent rarement : net pour Atlantis (2 vidéos), pas pour Downtown [essais].
- Plusieurs étapes et dossiers à connaître ; pas d'interface.
- Qualité jugée surtout à l'œil ; les métriques automatiques ont trompé deux fois [essais].
- Calculs longs, COLMAP sur CPU.

## Défauts à corriger, par priorité

| # | Gravité | Problème | Preuve | Correction |
|---|---|---|---|---|
| 1 | **Critique** | `poses` avec `--out` égal au dossier parent des images **efface les images d'entrée** | reproduit | Refuser si la sortie contient l'entrée, comme `dedup` |
| 2 | Élevée | `regroup`, `verify`, `train`, `site` effacent aussi des dossiers de sortie sans contrôle | code | Même garde-fou partout |
| 3 | Élevée | La recherche garde 5 voisins, toutes vidéos confondues : des quasi-doublons d'une même vidéo peuvent évincer les autres vidéos | mécanisme reproduit ; effet réel en hypothèse | k voisins **par autre vidéo** |
| 4 | Élevée | Placement des caméras instable (108, 63, 65 bien placées) | essais | `--essais` atténue ; essayer GLUEMAP, partager la focale sur les plans sans zoom |
| 5 | Élevée | Les contrôles (caméras éloignées, vidéos mal reliées à 10 %) ratent des modèles faux | essais | Juger par le rendu ; retirer une vidéo entière pour l'évaluer |
| 6 | Élevée | Licences non renseignées, captures déjà publiées ; `A_VERIFIER` est accepté | reproduit, code | Remplir `sources.yaml`, refuser les valeurs factices, retirer les captures si la licence l'interdit |
| 7 | Moyenne | Deux images de numéros proches d'une même série ne sont jamais comparées : bloque les photos | reproduit | N'appliquer l'écart temporel qu'aux vidéos |
| 8 | Moyenne | Une image sans numéro dans son nom fait planter la recherche | reproduit | Numéro facultatif |
| 9 | Moyenne | Relancer `poses` écrase le modèle précédent, même s'il était bon | code, essais | Dossier par essai, ou refus sans `--force` |
| 10 | Moyenne | PSNR mesuré sur des images voisines de l'entraînement : optimiste | code | Vidéo ou segment entier mis de côté |
| 11 | Moyenne | Couleurs entre vidéos non harmonisées ; ciel, eau, logos non masqués | code | Masques (Brush les accepte), apparence par vidéo |
| 12 | Moyenne | Valeurs par défaut incohérentes (`frames_import`, `groups_light`, `groups_multi`) | code | Un seul jeu de chemins, dans un fichier de configuration |

## Lacunes d'industrialisation

| Sujet | État | À faire |
|---|---|---|
| Reproductibilité | versions non fixées, MegaLoc chargé sans version précise | fichier de verrouillage, révision fixée |
| Dépendances | PyTorch, torchvision, LightGlue non déclarés | les documenter dans un fichier d'environnement |
| CI | Linux seulement, alors que l'usage est sous Windows ; partie GPU non testée | ajouter `windows-latest` |
| Docker / CD | l'image ne fait que l'extraction | la documenter ou l'étendre |
| DVC | jamais exécuté | l'utiliser ou le retirer |
| Traçabilité | MLflow sans version du code ni des données | enregistrer le commit et l'empreinte des images |
| Passage à l'échelle | matrice de similarité entière en mémoire (environ 1,3 Go pour 18 000 images) | recherche par blocs ou FAISS |
| Licence du code | aucune | en choisir une (MIT, par exemple) |
| Aertek Reality Studio | jamais testé | un essai avec `atlantis_propre` |
| Tout Dubaï | pas de géolocalisation ni d'assemblage | un modèle par zone, puis carte |

## Ajouter des photos

**Intérêt :** angles manquants, détails plus fins, façades vues de près.

**Risques :** autre année (chantiers), filtres, grand angle de téléphone, et surtout vue au sol trop
différente des vues aériennes pour se raccorder. Il faut des vues intermédiaires.

**Sans changer le code :** mettre les photos d'un bâtiment dans `data\photos\nom` (JPG, noms
`photo_000000.jpg`, etc.), puis donner ce dossier à `site` avec les groupes vidéo. La recherche
automatique (`retrieval`) ne sait pas encore traiter les photos (défauts 7 et 8).

**À faire ensuite :** commande `import_photos` qui garde les métadonnées (focale), convertit le
HEIC, et note auteur et licence.

## Ordre conseillé

1. Défauts 1 et 2 (perte de données).
2. Licences (défaut 6).
3. Voisins par vidéo et photos (défauts 3, 7, 8) : c'est le cœur de l'objectif.
4. Essai de GLUEMAP sur Downtown, évaluation par vidéo retirée.
5. Masques et couleurs, puis carte.
