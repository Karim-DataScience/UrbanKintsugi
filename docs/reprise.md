# Reprise du projet UrbanKintsugi

Je suis Karim, étudiant en Master 2. Réponds en français et donne-moi toujours les commandes
PowerShell et git à exécuter, écrites dans ta réponse.

**Projet personnel :** regrouper par bâtiment des images de plusieurs vidéos (et bientôt des photos)
de Dubaï pour que les unes comblent les trous des autres, puis reconstruire en 3D (rendu réaliste).

**Dépôt :** https://github.com/Karim-DataScience/UrbanKintsugi (lis le README et `docs/`).
**Mon PC :** Windows, PowerShell 5.1, RTX 5070 Ti 12 Go, 32 Go de RAM, environnement conda
`urbankintsugi`, dépôt dans `D:\UrbanKintsugi`, Brush dans `tools\brush`.
**Livraison habituelle :** un zip à extraire avec
`Expand-Archive "$HOME\Downloads\nom.zip" -DestinationPath D:\UrbanKintsugi -Force`,
une branche par étape, puis Pull Request.

**Où j'en suis :** la chaîne fonctionne. Meilleurs modèles : `data\poses_multi\atlantis_propre`
et `data\poses_multi\batiment_2`. Mon `sources.yaml` local est modifié, non commité, avec des
valeurs de remplissage.

**Attention :** ne jamais lancer `poses` avec `--out` égal au dossier parent des images.

**Objectifs de cette discussion**, d'après `docs/audit.md` :
1. corriger les pertes de données (défauts 1 et 2) ;
2. permettre d'ajouter des photos, et chercher des voisins dans chaque vidéo (défauts 3, 7, 8) ;
3. ensuite : essai de GLUEMAP sur Downtown.

Reste sur ces objectifs. Dis clairement ce qui a été testé et ce qui ne l'a pas été.
