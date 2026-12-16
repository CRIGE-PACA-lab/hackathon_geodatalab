# Défi 2 - Hackathon Geodatalab 2026 - Communes forestières PACA - site d'Aix
## Quelles essences pour régénérer les pins sylvestres dépérissants des Alpes-Maritimes ?

### CONTENU

- Synthese_methode.pdf : la méthode, les résultats, leur fiabilité et les limites (4 pages).
- bon_diapo_methode.pptx : diaporama de présentation (6 diapositives).
- Carte_interactive_Defi2.html : carte interactive. Double-cliquer pour l'ouvrir dans un navigateur.
  C'est la même carte que celle du lien du diaporama : https://claude.ai/artifact/EdGsooKnCTMvn9z2nqUvMD
- Projet_QGIS/projet_adaptation_essences_06.qgz : projet QGIS (52 couches, 10 mises en page).

### PROJET QGIS

- Décompresser tout le dossier avant d'ouvrir le projet : ne pas l'ouvrir depuis le zip.
- Garder les sous-dossiers à côté du fichier .qgz : les chemins sont relatifs.
- Projet enregistré avec QGIS 4.2.2. Système de coordonnées : RGF93 / Lambert-93 (EPSG:2154).
- Couche principale : 03_resultats/indicateur_homogene_100m/indicateur_adaptation_06.gpkg
  (mailles de 1 ha et synthèse par commune).
- Pour les surfaces, additionner le champ noyau_ha. Ne pas compter 1 ha par maille.

### À LIRE AVANT D'UTILISER LES RÉSULTATS

L'indicateur mesure une compatibilité avec le milieu, pas la survie des arbres. Comparé à des observations,
il concorde pour 5 essences sur 9, mais faiblement pour le pin noir et le chêne pubescent ; le cèdre n'a pas
pu être testé. Les résultats servent à choisir des essences à tester, de préférence en mélange, après un
diagnostic de terrain.

Les sources des données, leurs licences et la méthode détaillée sont dans le dossier complet du projet.
Vérifier les licences avant de diffuser les données de ce dossier.
