# Sensibilité des sols à l'érosion hydrique : guide méthodologique pas à pas

*Geodatalab 2026, zone pilote du Bergeracois (Dordogne)*

## Groupe n°A - Défis 1 : 

**Elèves AgroParisTech :** Eliott DREUX, Ali MOHAMED, Margot DESSARTINE 

**Elèves IDgéo :**

Ce guide décrit **toute la chaîne de traitements**, des données brutes jusqu'aux rasters qui entrent dans l'arbre de décision MESALES. Il est écrit pour être **rejoué** : sur le Bergeracois pour vérifier nos résultats, ou sur un autre territoire. Chaque étape donne l'outil, les paramètres, le résultat attendu et un contrôle.

---

## Sommaire

- [Présentation](#présentation)
- [0. Avant de commencer](#0-avant-de-commencer)
- [1. Raster n° 1 : la couverture du sol](#1-raster-n-1--la-couverture-du-sol)
- [2. Raster n° 2 : le sol (battance et érodibilité)](#2-raster-n-2--le-sol-battance-et-érodibilité)
- [3. Raster n° 3 : les pentes](#3-raster-n-3--les-pentes)
- [4. Raster n° 4 : le climat (érosivité)](#4-raster-n-4--le-climat-érosivité)
- [5. Raster final : l'aléa érosion](#5-raster-final--laléa-érosion)
- [6. Contrôle d'ensemble des rasters](#6-contrôle-densemble-des-rasters)
- [7. Reproduire sur un autre territoire](#7-reproduire-sur-un-autre-territoire)
- [Références](#références)

---

## Présentation

L'érosion hydrique arrache la terre des parcelles quand la pluie ruisselle. Elle appauvrit les sols agricoles, et elle envoie des coulées de boue et des sédiments vers les routes, les habitations et les cours d'eau. Le défi consiste à **cartographier la sensibilité des sols à cette érosion** sur le Bergeracois.

Nous reprenons la **méthode MESALES** (Modèle d'Évaluation Spatiale de l'ALéa Érosion des Sols). Elle a été développée par l'INRA (Le Bissonnais et al., 2002) et le BRGM (guide méthodologique de 2006, rapport RP-55049-FR). Le BRGM l'a appliquée récemment sur le territoire de l'EPAGE Sequana (rapport **RP-71289-FR**, 2022), qui nous sert de guide.

MESALES est un **arbre de décision** qui croise cinq facteurs :

1. l'**occupation du sol**, c'est-à-dire la façon dont le sol est couvert selon la période de l'année ;
2. la **battance**, la tendance du sol à former une croûte en surface sous l'impact des gouttes ;
3. la **pente** ;
4. l'**érodibilité**, la facilité avec laquelle les particules du sol sont arrachées ;
5. le **climat**, c'est-à-dire l'agressivité des pluies.

**Pourquoi MESALES ?**
- C'est la **méthode de référence en France** pour cartographier l'aléa érosion à l'échelle régionale. Elle est utilisée par l'INRAE et le BRGM.
- Elle est **qualitative** : chaque facteur est rangé en classes, et l'arbre combine ces classes. Il n'y a donc pas besoin de mesures d'érosion pour la caler, ce qui convient à une zone sans mesures comme la nôtre.
- Elle utilise des **données publiques et disponibles** : sols, MNT, occupation du sol, météo.
- Elle est **transparente** : chaque classe de la carte finale s'explique par la combinaison des facteurs.

**Organisation.** Chaque groupe produit un raster pour un facteur. Les rasters sont ensuite combinés avec l'arbre de décision.

| Raster | Facteur | Données | Valeurs | Outils |
|---|---|---|---|---|
| n° 1 | Couverture du sol | RPG 2025, OCS 2025 (IGN) | classes 1 à 10 | QGIS |
| n° 2 | Sol : battance et érodibilité | Carte des sols du Bergeracois au 1/25 000 (Bordeaux Sciences Agro) | classes 0 à 5 | QGIS, sans Python |
| n° 3 | Pentes | RGE ALTI (IGN), bassins versants | 8 classes de pente | Script Python dans QGIS + GRASS |
| n° 4 | Climat : érosivité | Données mensuelles Météo-France, station de Bergerac (2025-2026) | Q1 à Q5, par saison | Excel, puis QGIS |

---

## 0. Avant de commencer

### 0.1 Logiciels

| Logiciel | Version | Pour |
|---|---|---|
| QGIS | **3.28 ou plus récent** | Tous les rasters |
| Extension **GRASS GIS provider** | activée dans le gestionnaire d'extensions | Pentes et écoulements (`r.watershed`, `r.stream.extract`, `r.neighbors`) |
| Excel (ou LibreOffice Calc) | — | Climat |

> **QGIS 3.28 sous Windows** : l'outil GDAL « Calculatrice raster » (`gdal_calc`) peut planter avec une erreur `UnicodeDecodeError`. Utiliser à la place la **Calculatrice raster du menu Raster** ou l'outil natif **Reclassification par table**.

### 0.2 Règles communes à tous les rasters

| Règle | Valeur | Pourquoi |
|---|---|---|
| Système de coordonnées | **Lambert 93 (EPSG:2154)** | SCR officiel en France métropolitaine, en mètres |
| Grille commune | **celle du MNT : 5 m**, 12 494 × 10 613 pixels, emprise X 469 160 – 531 630 m, Y 6 392 830 – 6 445 895 m | Les rasters doivent se superposer pixel à pixel pour être croisés. 5 m est la résolution du RGE ALTI : la donnée la plus fine, les autres s'y ajustent |
| Raster de référence | **`pente_classes.tif`** (produit au § 3) | C'est lui qui porte la grille : on l'utilise pour « Calculer l'emprise depuis la couche » |
| Valeur « pas de donnée » | **0** pour le sol et le climat (255 pour les pentes) | 0 est lu comme « aléa non pertinent » par l'arbre (cours d'eau, zones urbanisées) |
| Type de données | **Byte** (entier de 0 à 255) | Les classes sont des petits entiers : fichiers 4 fois plus légers qu'en Float32 |
| Format | GeoTIFF pour les rasters, **un GeoPackage par groupe** pour les vecteurs | Un seul fichier par thème, facile à partager |

### 0.3 Ordre conseillé

Le raster des pentes fixe la grille : **le produire en premier** (§ 3). Les autres groupes peuvent préparer leurs données vecteur ou Excel en parallèle, puis rastériser sur `pente_classes.tif` une fois qu'il existe.

### 0.4 Données communes

- **Aire d'étude** (zone pilote) en vecteur polygone, Lambert 93.
- Pour **récupérer l'emprise** d'une couche qui contient beaucoup d'entités : Boîte à outils › **Emprise de la couche**. On obtient un seul rectangle.

---

## 1. Raster n° 1 : la couverture du sol

### 1.1 Données

| Donnée | Source | Contenu |
|---|---|---|
| **RPG 2025** | IGN (Registre parcellaire graphique) | Cultures déclarées à la PAC, parcelle par parcelle |
| **OCS 2025** | IGN (occupation du sol) | Occupation de tout le territoire : forêts, bâti, eau, milieux naturels… |
| Aire d'étude | — | Zone pilote |

### 1.2 Étapes

| # | Outil QGIS | Ce qu'on fait | Résultat |
|---|---|---|---|
| 1 | **Couper** (Vecteur › Géotraitement) | Découper le RPG et l'OCS sur l'aire d'étude | `rpg_zone`, `ocs_zone` |
| 2 | **Jointure OCS et RPG** | Rattacher à chaque surface de l'OCS la culture du RPG quand elle existe. Sur les surfaces agricoles, la culture du RPG prime ; ailleurs, on garde l'OCS | `occupation` |
| 3 | **Calculatrice de champs** | Nouveau champ `classe_os` (entier, 1 à 10), rempli d'après une table de correspondance « code OCS / culture RPG → classe » | `occupation` avec `classe_os` |
| 4 | **Rastériser** | Champ `classe_os`, mêmes réglages que pour le sol (§ 2.7) | **`occupation_sol.tif`** (1 à 10) |

**Les 10 classes de couverture**

| Classe | Couverture | Protection du sol |
|---|---|---|
| 1 | Sol nu | aucune |
| 2 | Jeunes pousses | très faible |
| 3 | Cultures matures | moyenne |
| 4 | Autres formations ligneuses | bonne |
| 5 | Espaces naturels dégradés | faible à moyenne |
| 6 | Prairies ou fourrages majoritaires | forte |
| 7 | Forêts | très forte |
| 8 | Zones artificielles non imperméables | — |
| 9 | Zones artificielles imperméables | — (pas de sol érodable) |
| 10 | Zones humides, surfaces en eau | — (pas de sol érodable) |



### 1.3 Contrôles
- Sélectionner par expression `"classe_os" IS NULL` : rien ne doit sortir dans l'aire d'étude.
- Comparer la surface de chaque classe (Boîte à outils › **Statistiques par catégories**) avec la réalité du territoire : le Bergeracois est surtout viticole, céréalier et forestier.

### 1.4 Justification des choix
- **Pourquoi croiser les deux ?** L'OCS seule ne distingue pas les cultures entre elles, et le RPG seul ne couvre que les parcelles agricoles déclarées. Leur jointure donne une couverture **complète** et **précise sur les cultures**, là où se joue l'essentiel de l'érosion.
- **Pourquoi ces classes ?** Ce qui compte pour l'érosion, c'est **la part du sol protégée par la végétation**. Un sol nu ou en jeunes pousses est très exposé, une prairie ou une forêt le protège. Les classes sont ensuite rattachées aux classes de couverture de MESALES.
- **Saisons.** La couverture d'une culture change dans l'année : un maïs laisse le sol nu au printemps et le couvre en été. MESALES raisonne donc par période (P1 octobre-janvier, P2 février-mars, P3 avril-juillet, P4 août-septembre).

### 1.5 Limites
- Le RPG ne couvre que les parcelles **déclarées à la PAC**.
- Une seule culture par parcelle et par an : les cultures intermédiaires (couverts d'hiver) n'apparaissent pas.

---

## 2. Raster n° 2 : le sol (battance et érodibilité)

Procédures QGIS complètes, avec toutes les expressions :
- carte du Bergeracois au 1/25 000 (celle que nous avons retenue) ;

### 2.1 ⚠️ Point critique : les données d'entrée changent d'un territoire à l'autre

**La règle de calcul (les triangles de texture) est la même partout. Ce qui change, ce sont les données de sol.** Il n'existe pas de base de sols unique et homogène en France. Chaque territoire a sa propre étude, avec son échelle, sa structure et ses manques. Sur le seul Bergeracois, nous avons dû traiter deux bases très différentes :

| | **Carte du Bergeracois, 1/25 000** (retenue) | **RRP Dordogne, 1/250 000** |
|---|---|---|
| Producteur | Bordeaux Sciences Agro (IGCS) | Référentiel régional pédologique |
| Polygones | `couverture-geographique-des-sols-du-bergeracois-25k` (PIGMA), 4 963 polygones, 112 UCS | `pedopaysages-du-departement-de-la-dordogne` (PIGMA) |
| Identifiant de l'UCS | `NO_UCS` (1 à 946) | `id_ucs` (971 à 18 973) |
| Sols par UCS | **1 seul sol (UTS) à 100 %** | **plusieurs** (jusqu'à 11 UTS) : il faut choisir le majoritaire |
| Format des mesures | **Tableur**, une ligne par UCS, mesures **en colonnes** | Base **DoneSol** (fichiers texte), mesures **en lignes** (`nom_var` / `val_mod`) |
| Strates disponibles | **strate 1 seulement** | toutes les strates |
| Épaisseur de la strate 1 | 8 à 60 cm | 10 à 45 cm |
| Sols sans analyses | 11 UCS sur 110 | aucune |
| Pièges d'import | décimales avec virgule lues comme du texte | encodage **windows-1252**, séparateur `;`, virgule décimale |
| Zones sans sol | `NO_UCS` = −4 (cours d'eau), −6 (zones urbanisées) | `id_ucs` 13302, 13303, 13304 |

**Conséquences pratiques**
- Les deux bases **ne se joignent pas entre elles** : ce sont deux études différentes, leurs numéros d'UCS ne correspondent pas. Il faut toujours joindre les polygones **avec la base sémantique de la même étude**.
- **Les étapes 1 et 2 ci-dessous changent selon la base** : immédiates au 1/25 000, plus longues au 1/250 000.
- Les noms de champs, les unités (g/kg ou %), la présence des éléments grossiers et le triangle de texture utilisé (Aisne, GEPPA…) **varient aussi**.

**Avant de commencer, répondre à ces questions** sur la base de sols du territoire :

| Question | Où regarder | Si la réponse est… | Alors |
|---|---|---|---|
| Quelle base couvre la zone, à quelle échelle ? | PIGMA, Géoportail, GisSol (Donesol) | plusieurs bases | prendre **la plus fine** ; garder l'autre pour un test de sensibilité |
| Les polygones et la table viennent-ils de la même étude ? | plage de valeurs des identifiants d'UCS | non | **chercher la bonne table**, sinon aucune jointure ne marchera |
| Une UCS contient-elle un ou plusieurs sols ? | champ `pourcent` | < 100 % | faire l'étape 2 « UTS majoritaire » |
| Les mesures sont-elles en colonnes ou en lignes ? | ouvrir la table | en lignes (`nom_var`, `val_mod`) | utiliser `aggregate()` (§ 3A de la procédure 1/250 000) |
| Quelles strates sont disponibles ? | champ `no_strate` | plusieurs | ne garder que **la strate 1** |
| Les taux d'argile, limon, sable existent-ils ? | champs `TAUX …` | absents pour certains sols | utiliser **la texture** en secours (§ 2.5) |
| Les nombres sont-ils lus comme des nombres ? | alignement dans la table d'attributs | alignés à gauche, virgule | les convertir avec `to_real(replace(…))` |
| Les éléments grossiers sont-ils renseignés ? | `ABONDANCE_EG` | absents | les traiter comme 0 et le signaler |

### 2.2 Préparer le projet

1. Projet › Propriétés › SCR = **EPSG:2154**. Enregistrer sous `sol.qgz`. Travailler dans un seul GeoPackage **`sol.gpkg`**.
2. **Polygones** : WFS PIGMA `https://www.pigma.org/fr/geoserv/sols_nouvelle_aquitaine/ows` (version 2.0.0), couche `couverture-geographique-des-sols-du-bergeracois-25k`. On peut aussi télécharger le shapefile sur la page PIGMA du jeu de données. Exporter dans `sol.gpkg` → **`ucs25k_polygones`**.
3. **Tableur** : glisser `export_donnees_sols_strate1_25K.xlsx` dans QGIS. Il s'ouvre comme une table sans géométrie. L'exporter dans `sol.gpkg` → **`sol25k`**.
4. Dans les expressions, les noms de champs avec des espaces se mettent **entre guillemets doubles** : `"TAUX ARGILE"`.

### 2.3 Étape 1 : jointure des polygones et du tableur (association UCS–UTS)

| Outil | Paramètres | Résultat attendu |
|---|---|---|
| Boîte à outils › **Joindre les attributs par valeur de champ** | Entrée `ucs25k_polygones`, champ **`NO_UCS`** · À joindre `sol25k`, champ **`no_ucs`** · Champs : `no_uts`, `pourcent`, `nom_uts`, `no_strate`, `prof_appar_moy`, `epais_moy`, `TAUX ARGILE`, `TAUX LIMON`, `TAUX SABLE`, `TAUX MO`, `ABONDANCE_EG`, `TEXTURE AISNE` · Type **un à un** · ne pas supprimer les entités non jointes | **`ucs25k_sol`** : 4 963 polygones |

**Contrôles**
- `"nom_uts" IS NULL` → seuls les cours d'eau (−4) et zones urbanisées (−6) sortent.
- Si **tout** est NULL, la jointure a raté : `NO_UCS` et `no_ucs` n'ont pas le même type. Créer un champ `to_int("NO_UCS")` et joindre dessus.

> **Variante 1/250 000 (DoneSol)** : deux jointures `l_ucs_uts` + `ucs` + `uts` → 520 lignes, une par couple UCS–UTS.

### 2.4 Étape 2 : sol majoritaire et strate de surface

**Sol majoritaire.** Au 1/25 000, rien à faire : `"pourcent" <> 100` → rien ne sort.

> **Variante 1/250 000** : champ `maximum("pourcent", group_by:="id_ucs")`, extraction des lignes où `"pourcent"` vaut ce maximum, puis, en cas d'égalité (29 UCS), on garde le plus petit `id_uts`. Résultat : 111 lignes, une par UCS.

**Strate de surface.** Le tableur ne contient que la strate 1 : `"no_strate" <> 1` → rien ne sort. Son épaisseur varie : on garde une trace des cas où elle ne couvre pas les 30 premiers cm, avec un champ entier **`couvre_030`** = `if("prof_appar_moy" + "epais_moy" >= 30, 1, 0)`.

| Cas | Nombre d'UCS |
|---|---|
| La strate 1 couvre exactement 0–30 cm | 23 |
| Elle dépasse 30 cm | 43 |
| Elle s'arrête avant 30 cm (`couvre_030` = 0) | 44 |

> **Variante 1/250 000** : les mesures sont en lignes dans `strate_quant`. On les va chercher avec `aggregate('strate_quant', 'max', "val_mod", "id_uts" = attribute(@parent, 'id_uts') AND "no_strate" = 1 AND "nom_var" = 'TAUX ARGILE')`, et de même pour `TAUX LIMON`, `TAUX SABLE`, `TAUX MO`, `ABONDANCE_EG`.

### 2.5 Étape 3 : pourcentages d'argile, de limon et de sable

Calculatrice de champs sur `ucs25k_sol`. ⚠️ Type **« Nombre décimal (réel) »**, jamais « Entier » (un entier arrondit 23,4 % à 23).

| Champ (décimal) | Expression | Rôle |
|---|---|---|
| `argile` | `to_real(replace(to_string("TAUX ARGILE"), ',', '.'))` | convertit le texte « 131,9 » en nombre 131.9 |
| `limon` | `to_real(replace(to_string("TAUX LIMON"), ',', '.'))` | idem |
| `sable` | `to_real(replace(to_string("TAUX SABLE"), ',', '.'))` | idem |
| `mo` | `to_real(replace(to_string("TAUX MO"), ',', '.'))` | matière organique, pour le scénario de l'objectif 2 |
| `eg` | `to_real(replace(to_string("ABONDANCE_EG"), ',', '.'))` | éléments grossiers, en % |
| `argile_pct` | `100 * "argile" / ("argile" + "limon" + "sable")` | % de la terre fine |
| `limon_pct` | `100 * "limon" / ("argile" + "limon" + "sable")` | idem |
| `sable_pct` | `100 * "sable" / ("argile" + "limon" + "sable")` | idem |

On divise par le total parce que argile + limon + sable ne fait pas toujours 1 000 g/kg (de 832 à 1 017 au 1/25 000, de 637 à 1 125 au 1/250 000) ; les triangles demandent une somme de 100 %.

### 2.6 Étape 4 : classes de battance et d'érodibilité

**4A. Triangles de texture** (Cerdan et al., règles de pédotransfert de MESALES). Nouveaux champs **entiers** :

`battance_triangle` :
```
CASE WHEN "argile_pct" IS NULL THEN NULL WHEN "argile_pct" > 50 THEN 1 WHEN "argile_pct" > 30 AND "limon_pct" < 20 THEN 1 WHEN "argile_pct" > 30 THEN 2 WHEN "limon_pct" < 25 THEN 2 WHEN "argile_pct" >= 20 OR "sable_pct" >= 50 THEN 3 WHEN "argile_pct" < 15 AND "sable_pct" < 35 THEN 5 ELSE 4 END
```

`erodibilite_triangle` :
```
CASE WHEN "argile_pct" IS NULL THEN NULL WHEN "argile_pct" > 50 THEN 1 WHEN "argile_pct" > 30 THEN 2 WHEN "argile_pct" > 20 AND "sable_pct" < 50 THEN 3 WHEN "argile_pct" >= 10 THEN 4 ELSE 5 END
```

`CASE` teste les conditions **dans l'ordre** et s'arrête à la première vraie. L'ordre des lignes est donc important.

| Classe | Battance | Érodibilité |
|---|---|---|
| 1 (très faible) | argile > 50 %, ou argile > 30 % et limon < 20 % | argile > 50 % |
| 2 | argile > 30 %, ou limon < 25 % | argile > 30 % |
| 3 | argile ≥ 20 %, ou sable ≥ 50 % | argile > 20 % et sable < 50 % |
| 4 | le reste | argile ≥ 10 % |
| 5 (très forte) | argile < 15 % et sable < 35 % | le reste |

**4B. Combler les sols sans analyse avec la texture de l'Aisne.** 11 UCS n'ont pas de % : leurs deux colonnes sont vides. On leur donne la classe la plus fréquente observée pour leur texture, calculée sur ~780 strates qui ont à la fois la texture et les %.

1. Sélectionner par expression `"battance_triangle" IS NULL`.
2. Calculatrice, cocher **« Ne mettre à jour que les entités sélectionnées »** et **« Mise à jour d'un champ existant »** → `battance_triangle` :
   ```
   map_get(map('A',2,'AL',2,'ALO',1,'AS',2,'LA',3,'LAS',3,'LL',3,'LLS',5,'LM',5,'LMS',5,'LS',4,'LSA',3,'S',2,'SA',2,'SL',2), "TEXTURE AISNE")
   ```
3. Même chose sur `erodibilite_triangle` :
   ```
   map_get(map('A',2,'AL',2,'ALO',1,'AS',2,'LA',3,'LAS',3,'LL',3,'LLS',5,'LM',4,'LMS',4,'LS',4,'LSA',3,'S',5,'SA',4,'SL',5), "TEXTURE AISNE")
   ```
4. **UCS 911** (ni % ni texture) : à la main, **4 / 4**, d'après le nom du sol (« limono-sableux »), à dire d'expert.
5. Ce qui reste vide (cours d'eau, zones urbanisées) : **0** dans les deux colonnes.

**4C. Éléments grossiers.** Sur toutes les entités, mise à jour de `erodibilite_triangle` : moins une classe au-delà de 30 % de cailloux.
```
if(coalesce("eg", 0) > 30 AND "erodibilite_triangle" > 1, "erodibilite_triangle" - 1, "erodibilite_triangle")
```

Exporter → **`ucs25k_classes`**, la carte vecteur livrable.

**Contrôles**
- `"battance_triangle" IS NULL OR "erodibilite_triangle" IS NULL` → rien.
- Répartition sur les 110 UCS :

| Classe | 1 | 2 | 3 | 4 | 5 |
|---|---|---|---|---|---|
| Battance | 3 | 42 | 39 | 21 | 5 |
| Érodibilité | 5 | 27 | 25 | 40 | 13 |

- Joindre [`controle_classes_ucs_25k.csv`](data/sol/controle_classes_ucs_25k.csv) sur `NO_UCS` ↔ `no_ucs` : les classes doivent être identiques. 

### 2.7 Étape 5 : rastériser sur la grille du MNT

**Raster › Conversion › Rastériser (vecteur vers raster)**, une fois pour chaque champ :

| Paramètre | Valeur | Piège à éviter |
|---|---|---|
| Couche source | `ucs25k_classes` | — |
| Champ à utiliser | `battance_triangle` (puis `erodibilite_triangle`) | — |
| Valeur fixe | **vide** (cliquer sur ✕) | une valeur fixe remplace la classe partout |
| Unités | Unités géoréférencées | — |
| Résolution horizontale | **5** | — |
| Résolution verticale | **5** | 0 donne des pixels de hauteur nulle |
| Emprise | **▾ › Calculer depuis la couche › `pente_classes`** | sans emprise, la grille ne tombe pas sur celle de la pente |
| NoData | **0** | — |
| Paramètres avancés › Type | **Byte** | Float32 par défaut, 4 fois plus lourd |
| Rasterisé | **Enregistrer vers un fichier** : `battance.tif`, `erodibilite.tif` | un fichier temporaire est perdu à la fermeture |

**Contrôle avant d'exécuter**, dans la console GDAL en bas de la fenêtre :
```
gdal_rasterize -l … -a battance_triangle -tr 5.0 5.0 -a_nodata 0.0 -te 469160.0 6392830.0 531630.0 6445895.0 -ot Byte -of GTiff …
```
Vérifier `-tr 5.0 5.0`, `-te` suivi des coordonnées de la pente, `-ot Byte`, et l'absence de `-burn`.

**Contrôle après** : Propriétés › Information → **12 494 × 10 613 pixels**, pixel de 5 m.

### 2.8 Justification des choix
- **Le 1/25 000 plutôt que le 1/250 000** : dix fois plus précis sur la zone pilote, et ses UCS sont pures, ce qui évite de choisir un sol dominant par unité. Le 1/250 000 reste utile pour un test de sensibilité à l'échelle.
- **La strate de surface uniquement** : la battance (croûte de quelques millimètres) et l'arrachement des particules se passent **à la surface**. Les 30 premiers cm correspondent à l'horizon de labour, retenu par le BRGM. Dans les sols lessivés, fréquents dans le Bergeracois, l'argile a migré en profondeur : une moyenne sur tout le profil **sous-estimerait l'aléa**.
- **Les % plutôt que les classes de texture** : les textures sont surtout données dans le triangle de l'Aisne, alors que le tableau de MESALES est en GEPPA. Les deux triangles ne découpent pas les textures de la même façon. Les % se placent directement dans les triangles de pédotransfert.
- **Les éléments grossiers** : les cailloux en surface protègent le sol de l'impact des gouttes, d'où la classe en moins au-delà de 30 %.
- **La texture de l'Aisne en secours** : plutôt que de laisser des trous, on utilise la classe la plus fréquente pour cette texture. 99 UCS sur 110 restent classées par leur granulométrie mesurée.
- **Deux rasters séparés** : la battance et l'érodibilité interviennent à deux endroits différents de l'arbre.

### 2.9 Limites
- Pour **44 UCS sur 110**, la strate 1 fait moins de 30 cm : sa texture ne représente que le haut de l'horizon de labour (`couvre_030` = 0).
- **11 UCS** sont classées par leur texture ou à dire d'expert, pas par des mesures (`"argile_pct" IS NULL`).
- Une UCS est une **moyenne** : la variabilité du sol à l'intérieur d'un polygone n'est pas représentée.
- La méthode vise l'érosion **diffuse et en rigoles**, pas les ravines.

---

## 3. Raster n° 3 : les pentes

Le script **`relief_hydro.py`** (groupe Relief) produit, à partir d'un MNT, le facteur pente de MESALES : la **pente pondérée par l'aire drainée**. Il calcule au passage l'ombrage, les pentes en 8 classes, les écoulements, les axes d'écoulement et un bilan des surfaces par classe. Il suit le rapport RP-71289-FR (§ 2.2.3) ; la pondération reprend le Tableau 7 (Cerdan et al., 2006).

### 3.1 Données

| Donnée | Source |
|---|---|
| **RGE ALTI** | IGN, dalles de MNT (`.asc` ou `.tif`) |
| **Bassins versants** | IGN |
| Aire d'étude | — |

### 3.2 Régler le fichier de paramètres

Tous les réglages sont dans **`parametres_relief.json`** : le script n'a pas à être modifié d'une zone à l'autre.

| Clé | Obligatoire | Contenu | Valeur Bergeracois |
|---|---|---|---|
| `mnt` | oui | Raster unique, ou dossier de dalles (assemblé en VRT) | dossier des dalles RGE ALTI |
| `zone_pilote` | oui | Couche polygone de la zone d'étude | `donnees.gpkg\|layername=zone_pilote` |
| `bassins_versants` | non | Si renseignée, l'emprise de calcul = bassins qui touchent la zone pilote | `donnees.gpkg\|layername=bv` |
| `tampon_m` | oui si pas de bassins | Sinon, emprise = zone pilote + tampon | 500 |
| `dossier_sortie` | oui | Dossier des résultats (créé s'il n'existe pas) | — |
| `resolution_m` | oui | Résolution du MNT de calcul | **5** |
| `seuil_talweg_ha` | oui | Taille minimale des sous-bassins | 20 |
| `seuil_axes_ha` | non (1) | Aire drainée à partir de laquelle un axe d'écoulement est tracé | 1 |
| `memoire_mo` | oui | Mémoire allouée à GRASS | 4096 |
| `convergence_mfd` | oui | Convergence de l'écoulement multidirectionnel (1 à 10) | 5 |
| `lissage_rayon_m` | non (0) | Lissage des raccords de dalles ; 0 = aucun | 0 |
| `raster_poids_alea` | non | Active l'étape 6 (accumulation pondérée par l'aléa) | vide |

Dans le JSON, écrire les chemins avec `/` (un `\` doit être doublé). Une clé optionnelle vide (`""`) est traitée comme absente.

### 3.3 Lancer le script
1. Remplir `parametres_relief.json`.
2. Ligne 27 de `relief_hydro.py`, faire pointer `PARAMS_JSON` vers ce fichier.
3. QGIS › **Console Python** › Éditeur › ouvrir `relief_hydro.py` › **Exécuter**.
4. Suivre la progression dans la console : une ligne horodatée par étape.

À la fin, les couches principales sont chargées dans un groupe « Relief et hydro ».

### 3.4 Ce que fait le script, étape par étape

Chaque étape vérifie que son fichier de sortie existe avant de passer à la suivante.

| Étape | Traitement | Détail |
|---|---|---|
| 0. Paramètres | Lecture et contrôle du JSON | Seuils convertis en nombre de mailles : à 5 m, 1 ha = 400 mailles, 20 ha = 8 000 mailles |
| 1. MNT | Assemblage, découpe, rééchantillonnage | Dalles assemblées en VRT (Lambert 93 imposé, les `.asc` n'ont pas de SCR) · emprise = bassins versants qui touchent la zone (ou tampon) · découpe à 5 m, interpolation bilinéaire, Float32 · lissage optionnel · ombrage multidirectionnel |
| 2. Pentes | Pente en %, 8 classes, code MESALES | Tableau ci-dessous |
| 3. Écoulements | `r.watershed` en écoulement multidirectionnel (MFD) | Accumulation → aire drainée (ha) → **pente pondérée** (Tableau 7) · sous-bassins vectorisés |
| 4. Axes d'écoulement | `r.stream.extract` dès `seuil_axes_ha` | Chaque tronçon reçoit sa longueur, son aire drainée et une classe : < 1 ha, 1-20 ha (axe de concentration), > 20 ha (talweg principal) |
| 5. Statistiques | Surface et part de chaque classe | Pente brute et pente pondérée |
| 6. Aléa (optionnel) | Accumulation pondérée par l'aléa amont | Pour la suite du projet |

**Classes de pente**

| Rang | Pente | Code MESALES |
|---|---|---|
| 1 | 0 – 1 % | 0 |
| 2 | 1 – 2 % | 1 |
| 3 | 2 – 5 % | 2 |
| 4 | 5 – 10 % | 5 |
| 5 | 10 – 15 % | 10 |
| 6 | 15 – 30 % | 15 |
| 7 | 30 – 75 % | 30 |
| 8 | > 75 % | 75 |

**Pondération par l'aire drainée** (Tableau 7)

| Aire drainée de la maille | Effet sur la classe de pente |
|---|---|
| < 1 ha | inchangée |
| 1 à 20 ha | + 1 classe |
| > 20 ha | + 2 classes |

La classe pondérée est plafonnée au rang 7 (code 30) ; une maille déjà au rang 8 reste à 75.

### 3.5 Fichiers produits

| Fichier | Contenu |
|---|---|
| **`pente_ponderee.tif`** | **Entrée de l'arbre MESALES** : code de pente pondéré (nodata 255) |
| **`pente_classes.tif`** | Code de pente brut, 8 classes (nodata 255) : **raster de référence pour la grille** |
| `pente_rang.tif` | Rang de pente 1 à 8 |
| `aire_drainee_ha.tif` | Aire drainée en ha |
| `axes_ecoulement.gpkg` | Axes d'écoulement (`long_m`, `aire_ha`, `classe`) |
| `bassins.gpkg` | Sous-bassins vectorisés |
| `stats_pentes.csv` | Surface et part par classe (séparateur `;`) |
| `ombrage.tif`, `mnt_5m.tif` | Ombrage et MNT découpé à 5 m |

### 3.6 Dépannage
- **« Algorithme GRASS introuvable »** : activer l'extension GRASS GIS provider.
- **« Masque vide »** : aucun bassin ne touche la zone pilote. Vérifier le nom de couche du GeoPackage, les géométries et le SCR.
- **SCR des dalles** : Lambert 93 est imposé ; des dalles dans un autre SCR donneraient un MNT faux.
- **Temps de calcul** : `r.watershed` peut prendre plusieurs minutes ; augmenter `memoire_mo`.
- **Relance** : chaque exécution ajoute un groupe « Relief et hydro » ; supprimer l'ancien.
- `stats_pentes.csv` couvre toute l'emprise de calcul (bassins compris), pas seulement la zone pilote.

### 3.7 Justification des choix
- **RGE ALTI à 5 m** : MNT de référence en France, assez fin pour voir les ruptures de pente à l'échelle de la parcelle, assez léger pour toute la zone.
- **Découpe par bassins versants** : l'eau qui ruisselle sur la zone peut venir de plus haut. Calculer l'aire drainée sur les bassins entiers évite de la sous-estimer au bord de la zone.
- **Pondération par l'aire drainée** : à pente égale, un pixel qui reçoit le ruissellement d'un grand versant s'érode davantage (rigoles, ravines). C'est la règle de MESALES.
- **Écoulement multidirectionnel** : il répartit l'eau entre plusieurs voisins, ce qui est plus réaliste sur des versants.
- **Script et JSON** : la chaîne se rejoue à l'identique, sur une autre zone, en ne changeant que le JSON.

---

## 4. Raster n° 4 : le climat (érosivité)

Procédure détaillée : [`src/climat/PROCEDURE_CLIMAT.md`](src/climat/PROCEDURE_CLIMAT.md).

### 4.1 Ce que demande MESALES, et pourquoi on ne peut pas le calculer

MESALES utilise l'**érosivité des pluies** (facteur R), en **MJ·mm·ha⁻¹·h⁻¹·an⁻¹**, rangée en 5 classes (Q1 : 0-100, Q2 : 100-300, Q3 : 300-700, Q4 : 700-1 000, Q5 : > 1 000). Elle se calcule **averse par averse**, à partir de l'énergie de la pluie et de son intensité maximale sur 30 minutes : il faut des pluies mesurées **au pas de quelques minutes**, sur de nombreuses années.

Le fichier fourni ne donne que des **cumuls mensuels** : **l'indice de MESALES ne peut pas être calculé**. On l'approche par la pluie moyenne mensuelle de chaque saison, avec l'hypothèse que **plus il pleut, plus le sol est exposé**.

### 4.2 Données

| Donnée | Détail |
|---|---|
| Fichier | `MENSQ_24_latest-2025-2026.csv` (Météo-France, données mensuelles, département 24, sur meteo.data.gouv.fr) |
| Station | BERGERAC, n° 24037005, 49 m |
| Période | janvier 2025 – novembre 2026 (23 mois) |
| Colonnes utilisées | `AAAAMM` (année et mois), `RR` (cumul mensuel de pluie en mm), `QRR` (code qualité : 1 = validée, 9 = provisoire) |

### 4.3 Étapes dans Excel

| # | Action | Détail |
|---|---|---|
| 1 | **Ouvrir le CSV** | Données › À partir d'un fichier texte/CSV · délimiteur **point-virgule** · origine du fichier **Anglais (États-Unis)**, sinon les décimales à point sont lues comme du texte |
| 2 | **Garder la station** | Filtrer `NUM_POSTE` = 24037005 si le fichier contient plusieurs stations |
| 3 | **Ajouter la saison** | Nouvelle colonne, `AAAAMM` en F : `=SI(OU(MOD(F2;100)=12;MOD(F2;100)<=2);"hiver";SI(MOD(F2;100)<=5;"printemps";SI(MOD(F2;100)<=8;"été";"automne")))` |
| 4 | **Moyenne par saison** | Tableau croisé dynamique : Lignes = Saison, Valeurs = `RR` en **Moyenne** |
| 5 | **Classer** | Moyenne en B2 : `=SI(B2<25;1;SI(B2<50;2;SI(B2<75;3;SI(B2<100;4;5))))` |

| Pluie moyenne mensuelle de la saison | Classe |
|---|---|
| < 25 mm | Q1 |
| 25 – 50 mm | Q2 |
| 50 – 75 mm | Q3 |
| 75 – 100 mm | Q4 |
| ≥ 100 mm | Q5 |

**Résultats pour Bergerac**

| Saison | Mois | Moyenne (mm/mois) | Classe |
|---|---|---|---|
| Printemps (mars-mai) | 6 | 54,8 | **Q3** |
| Été (juin-août) | 6 | 26,8 | **Q2** |
| Automne (sept.-nov.) | 6 | 69,4 | **Q3** |
| Hiver (déc.-févr.) | 5 | 73,6 | **Q3** |

L'hiver ne compte que 5 mois : décembre 2024 n'est pas dans le fichier.

### 4.4 Passer en raster

Avec une seule station, la classe est **la même sur toute la zone** pour une saison donnée : on crée **un raster constant par saison**, sur la grille de la pente.

**Méthode conseillée : Boîte à outils › Reclassification par table** (outil natif, fonctionne sous Windows)

| Paramètre | Valeur |
|---|---|
| Couche raster | `pente_classes` |
| Table de reclassification | une ligne : Minimum **0**, Maximum **255**, Valeur = **la classe de la saison** (3, 2, 3 ou 3) |
| Limites de plage | min ≤ valeur ≤ max |
| Valeur NoData en sortie | **0** |
| Type de données | **Byte** |
| Reclassé | `erosivite_printemps.tif`, `erosivite_ete.tif`, `erosivite_automne.tif`, `erosivite_hiver.tif` |

Les pixels nodata de la pente (255) restent nodata ; tous les autres prennent la classe de la saison.

**Variante : Raster › Calculatrice raster** (pas l'outil GDAL), couche de référence `pente_classes`, par exemple pour l'été :
```
("pente_classes@1" >= 0) * 2
```

| Fichier | Valeur |
|---|---|
| `erosivite_printemps.tif` | 3 |
| `erosivite_ete.tif` | 2 |
| `erosivite_automne.tif` | 3 |
| `erosivite_hiver.tif` | 3 |



### 4.6 Justification des choix
- **La pluie mensuelle comme indicateur** : c'est la seule donnée disponible, et l'érosivité augmente globalement avec la quantité de pluie.
- **Des tranches régulières de 25 mm** : découpage simple, choisi par l'équipe. Ce ne sont pas les seuils d'érosivité de MESALES.
- **Des saisons** : les cartes européennes d'érosivité utilisées par le BRGM (Ballabio et al., 2017) sont saisonnières, et la couverture du sol change selon la saison.
- **Excel plutôt qu'un SIG** : une seule station, le calcul est un simple tableau.

### 4.7 Limites
- L'érosion dépend surtout de l'**intensité** des pluies (orages), qu'un cumul mensuel ne voit pas. Les étés 2025 et 2026 sont secs (Q2) mais ont compté le plus de jours d'orage (15 et 14, colonne `NBJORAG`) : **l'été est probablement sous-estimé**.
- Une seule station et deux ans de données : c'est le climat récent, pas une normale climatique.
- Pour aller plus loin : cartes saisonnières de Ballabio et al. (2017) sur ESDAC, ou données horaires Météo-France.

---

## 5. Raster final : l'aléa érosion

> **Partie à compléter.**

**Entrées** (toutes sur la grille de `pente_classes.tif`, 5 m, Lambert 93)

| Raster | Fichier | Valeurs |
|---|---|---|
| Couverture du sol | `occupation_sol.tif` | 1 à 10 |
| Battance | `battance.tif` | 0 à 5 |
| Pente pondérée | `pente_ponderee.tif` | 0, 1, 2, 5, 10, 15, 30, 75 |
| Érodibilité | `erodibilite.tif` | 0 à 5 |
| Climat | `erosivite_printemps.tif`, `erosivite_ete.tif`, `erosivite_automne.tif`, `erosivite_hiver.tif` | 1 à 5 |

**Étapes**
1. *Correspondance entre les saisons climatiques et les périodes de couverture de MESALES (P1 à P4) : à compléter.*
2. *Correspondance entre les 10 classes d'occupation et les classes de couverture de MESALES : à compléter.*
3. *Application de l'arbre de décision MESALES : à compléter.*
4. *Classes d'aléa en sortie : à compléter.*
5. *Contrôles et statistiques : à compléter.*

**Justification des choix** : *à compléter.*

---

## 6. Contrôle d'ensemble des rasters

Avant de lancer l'arbre, ouvrir **Propriétés › Information** de chaque raster et vérifier :

| Raster | Pixels | Taille de pixel | Emprise | Type | NoData |
|---|---|---|---|---|---|
| `pente_classes.tif` | 12 494 × 10 613 | 5 m | 469 160, 6 392 830 – 531 630, 6 445 895 | Byte | 255 |
| `pente_ponderee.tif` | 12 494 × 10 613 | 5 m | idem | Byte | 255 |
| `occupation_sol.tif` | 12 494 × 10 613 | 5 m | idem | Byte | 0 |
| `battance.tif` | 12 494 × 10 613 | 5 m | idem | Byte | 0 |
| `erodibilite.tif` | 12 494 × 10 613 | 5 m | idem | Byte | 0 |
| `erosivite_*.tif` (×4) | 12 494 × 10 613 | 5 m | idem | Byte | 0 |

Si un raster diffère, le refaire : **Raster › Projections › Aligner les rasters** peut le recaler sur `pente_classes`, en **plus proche voisin** (jamais bilinéaire, qui inventerait des classes intermédiaires).

---

## 7. Reproduire sur un autre territoire

| Raster | Ce qui change | Ce qui reste identique |
|---|---|---|
| **Pentes** | Le JSON : chemins du MNT, de la zone, des bassins versants | Le script, les classes, la pondération |
| **Sol** ⚠️ | **Tout le début** : la base de sols disponible, son échelle, son format, ses identifiants, ses champs, ses unités, ses manques (§ 2.1). Repasser la grille de questions du § 2.1 avant de commencer | Les triangles de battance et d'érodibilité, la règle des éléments grossiers, la rastérisation |
| **Climat** | La station (choisir la plus proche ou la plus représentative), la période, éventuellement plusieurs stations à interpoler | Les saisons, les seuils, la méthode de rastérisation |
| **Couverture** | Le millésime du RPG et de l'OCS ; la table de correspondance si la nomenclature change | Les 10 classes |

**Le sol est l'étape la moins automatique.** Les triangles se recopient tels quels, mais il faut d'abord comprendre la base de sols du territoire : quelle étude, quelle structure, quels manques. Compter du temps pour cette lecture des données, et toujours contrôler le résultat sur quelques UCS à la main.

---

## Références
- Desprats J.-F., Bourguignon A., Cerdan O., Le Bissonnais Y., Colmar A. (2006). *Guide méthodologique pour un zonage départemental de l'érosion des sols. Rapport n° 1 : étude de sensibilité sur le département de l'Hérault.* Rapport BRGM/RP-55049-FR.
- Landemaine V., Doney C. (2022). *Évaluation du risque ruissellement et coulée de boue sur le territoire de l'EPAGE Sequana : cartographie de l'aléa et du risque ruissellement et coulée de boue.* Rapport BRGM/RP-71289-FR.
- Le Bissonnais Y., Thorette J., Bardet C., Daroussin J. (2002). *L'érosion hydrique des sols en France.* INRA – IFEN.
- Ballabio C. et al. (2017). *Mapping monthly rainfall erosivity in Europe.* Science of the Total Environment, 579, 1298-1315.
- Référentiel des sols du Bergeracois au 1/25 000, Bordeaux Sciences Agro, publié sur PIGMA.
- Référentiel régional pédologique de la Dordogne (BDD_RRP_24), publié sur PIGMA.
- Météo-France, données climatologiques mensuelles, département 24.
- IGN : RGE ALTI, RPG 2025, OCS 2025, bassins versants.
