Depuis le fichier export_donnees_sols_strate1_25K
Le rendu des analyses de sols. La définition des champs se trouvent dans le dictionnaire Donesol.
Afin de déterminer la batance des horizons des différents sols qui composent la zone à étudier.
on utilise la fomrule du programme CERES de 1977

A rajouter : 
```
CHAMPS C 
Formule : 0,2*(pH de l'eau -7)
Champs Limon_fin taux
Limon_finF/100)*Total LIMON
Champs Limon Grossier taux
Total Limon - (Limon_finF/100)*Total LIMON)
```
```
Champs R
(1,5*(Limonf_fin_taux)+0,75*(Limon_grossier_taux))/(Taux_A+10*(MO)
```
```
Champ I 
SI(Ph>7;R-C;R)
```
```
Champ Indicateur_batance
5*(I-0,2)
```
La formule totale est utilisable si certaines conditions ne sont pas remplies. Ainsi si une des conditions est valide alors on met FALSE ce qui entraine que le taux de batance sera inévitablement à 0
On crée le champs Valide
```
SI(ABONDANCE_EG>15;"FALSE";SI(TAUX ARGILE>500);"FALSE";SI(CALC_TOT>250);"FALSE";SI(TAUX MO>TAUX ARGILE/2);"FALSE";"TRUE")
```

Puis l'indicateur vrai
```
SI(Valide="TRUE";Indicateur_batance;0)
```
Enregistrement en CSV

Dans QGIS récupérer la couche sur pigma :
La méthodologie de la réalisation de la carte est calquée sur la norme X31-560 de cartographie des sols. Les informations de la base de données suivent les exigences du modèle national DONESOL et du programme de cartographie d'inventaire IGCS. L’élaboration de cette carte des sols à l’échelle du 1/25000 est issue d’un travail d’interprétation et de synthèse de documents pédologiques existants sur le département de la Dordogne et dans la région du Bergeracois. Autant que faire se peut, toutes les études pédologiques anciennes à disposition ont été numérisées et prises en compte dans la base de données de cette étude.

25K_sols_bergeracois_v05112026

Import CSV avec Ajout de couches

Réalisation d'une jointure sur la couche  sur no_UCS

Création d'une symbologie graduée
