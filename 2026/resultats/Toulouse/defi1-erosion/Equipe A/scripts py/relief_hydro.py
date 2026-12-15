# -*- coding: utf-8 -*-
"""
Hackathon Geodatalab 2026 - Défi érosion hydrique
Rôle « Relief et hydro » : MNT, pentes, écoulements, talwegs

Chaîne rejouable (méthode MESALES, d'après le rapport BRGM RP-71289-FR, § 2.2.3) :
  0. Lecture et contrôle des paramètres (parametres_relief.json)
  1. MNT : assemblage des dalles, découpe zone + bassins / tampon, Lambert 93, 5 m
     + lissage optionnel des raccords, + ombrage
  2. Pentes en % -> 8 classes MESALES (codes 0,1,2,5,10,15,30,75)
  3. Écoulements : r.watershed (MFD) -> aire drainée (ha), directions, bassins
     -> pente pondérée par l'aire drainée (Tableau 7, Cerdan et al. 2006)
  4. Axes d'écoulement : r.stream.extract -> lignes + aire drainée + classe
  5. Statistiques : surface par classe (CSV)
  6. (Jalon 3, optionnel) accumulation pondérée par l'aléa amont

UTILISATION (QGIS 3.28+, extension GRASS activée) :
  1. Modifier les chemins dans parametres_relief.json (des / , pas de r"...")
     GPKG multicouche : "chemin.gpkg|layername=nom_couche"
  2. Modifier PARAMS_JSON ci-dessous
  3. Console Python > éditeur > ouvrir ce fichier > Exécuter

Chaque étape vérifie que son fichier de sortie existe ; en cas d'échec,
les dernières lignes renvoyées par GDAL/GRASS sont affichées.
"""

PARAMS_JSON = r"D:\HACKATHON\bergeracois\parametres_relief.json"

import os
import json
import glob
import time

from osgeo import gdal
from qgis.core import (QgsApplication, QgsProject, QgsRasterLayer, QgsVectorLayer,
                       QgsCoordinateReferenceSystem, QgsProcessingFeedback,
                       QgsField, QgsPointXY)
from qgis.PyQt.QtCore import QVariant
import processing

# ---------------------------------------------------------------------------
# Constantes MESALES
# ---------------------------------------------------------------------------
CODES_PENTE = [0, 1, 2, 5, 10, 15, 30, 75]          # rang 1..8 -> code MESALES
LIBELLES = ["0-1 %", "1-2 %", "2-5 %", "5-10 %", "10-15 %",
            "15-30 %", "30-75 %", "> 75 %"]
TABLE_RANG = [-1e9, 1, 1,   1, 2, 2,   2, 5, 3,   5, 10, 4,      # min <= v < max
              10, 15, 5,   15, 30, 6,   30, 75, 7,   75, 1e9, 8]
L93 = QgsCoordinateReferenceSystem("EPSG:2154")


# ---------------------------------------------------------------------------
# Outils
# ---------------------------------------------------------------------------
def log(msg):
    print(time.strftime("%H:%M:%S"), "-", msg)


def existe(chemin):
    return isinstance(chemin, str) and os.path.exists(chemin.split("|")[0])


class Retour(QgsProcessingFeedback):
    """Garde les messages GDAL/GRASS pour les afficher en cas d'échec."""
    def __init__(self):
        super().__init__()
        self.lignes = []

    def pushConsoleInfo(self, info):
        self.lignes.append(info)

    def reportError(self, error, fatalError=False):
        self.lignes.append("ERREUR : " + error)


def lancer(alg, params, sorties=("OUTPUT",)):
    """processing.run + contrôle que chaque sortie fichier a bien été créée."""
    fb = Retour()
    res = processing.run(alg, params, feedback=fb)
    manquantes = [str(res.get(k)) for k in sorties if not existe(res.get(k))]
    if manquantes:
        print("\n".join(fb.lignes[-20:]))
        raise RuntimeError("%s n'a pas produit : %s" % (alg, ", ".join(manquantes)))
    return res


def algo_grass(nom):
    """Identifiant GRASS selon la version de QGIS (grass: ou grass7:)."""
    reg = QgsApplication.processingRegistry()
    for prefixe in ("grass:", "grass7:"):
        if reg.algorithmById(prefixe + nom):
            return prefixe + nom
    raise RuntimeError("Algorithme GRASS '%s' introuvable : activer l'extension "
                       "'GRASS GIS provider'." % nom)


def sortie(nom):
    return os.path.join(P["dossier_sortie"], nom)


def charger(chemin, nom, groupe):
    if chemin.lower().endswith((".tif", ".vrt")):
        couche = QgsRasterLayer(chemin, nom)
    else:
        couche = QgsVectorLayer(chemin, nom, "ogr")
    if couche.isValid():
        QgsProject.instance().addMapLayer(couche, False)
        groupe.addLayer(couche)
    else:
        log("  /!\\ couche non chargée : " + chemin)


# ---------------------------------------------------------------------------
# 0. Paramètres
# ---------------------------------------------------------------------------
with open(PARAMS_JSON, encoding="utf-8") as f:
    P = json.load(f)

for k in ("mnt", "zone_pilote", "bassins_versants", "raster_poids_alea"):
    if P.get(k) and not existe(P[k]):
        raise FileNotFoundError("Paramètre '%s' : fichier introuvable -> %s" % (k, P[k]))
for k in ("zone_pilote", "bassins_versants"):
    if P.get(k) and not QgsVectorLayer(P[k], k, "ogr").isValid():
        raise RuntimeError("Paramètre '%s' : couche illisible -> %s" % (k, P[k]))

os.makedirs(P["dossier_sortie"], exist_ok=True)
RES = float(P["resolution_m"])
HA_PAR_MAILLE = RES * RES / 10000.0                    # 5 m -> 0,0025 ha
SEUIL_MAILLES = int(round(float(P["seuil_talweg_ha"]) / HA_PAR_MAILLE))
SEUIL_AXES_HA = float(P.get("seuil_axes_ha", 1))       # 1 ha = seuil du Tableau 7
SEUIL_AXES = max(1, int(round(SEUIL_AXES_HA / HA_PAR_MAILLE)))
MEMOIRE = int(P["memoire_mo"])
CONVERGENCE = int(P["convergence_mfd"])
R_WATERSHED = algo_grass("r.watershed")
R_STREAM = algo_grass("r.stream.extract")
log("Paramètres lus. Résolution %s m, seuil talweg %s ha = %d mailles"
    % (RES, P["seuil_talweg_ha"], SEUIL_MAILLES))

# ---------------------------------------------------------------------------
# 1. MNT
# ---------------------------------------------------------------------------
log("1. Préparation du MNT")

# 1a. Dossier de dalles -> VRT ; sinon fichier unique
if os.path.isdir(P["mnt"]):
    dalles = []
    for ext in ("*.asc", "*.tif", "*.tiff"):
        dalles += glob.glob(os.path.join(P["mnt"], "**", ext), recursive=True)
    if not dalles:
        raise RuntimeError("Aucune dalle .asc/.tif dans " + P["mnt"])
    log("  %d dalles -> assemblage virtuel" % len(dalles))
    mnt_source = lancer("gdal:buildvirtualraster", {
        "INPUT": dalles, "SEPARATE": False, "RESOLUTION": 1,      # plus fine
        "ASSIGN_CRS": L93,                                        # .asc sans SCR
        "OUTPUT": sortie("mnt_assemblage.vrt")})["OUTPUT"]
else:
    mnt_source = P["mnt"]

# 1b. Masque de découpe : bassins versants touchant la zone, sinon tampon
#     (zone pilote réparée : une géométrie invalide fait échouer GDAL / processing)
zone = lancer("native:fixgeometries", {
    "INPUT": P["zone_pilote"], "OUTPUT": sortie("zone_pilote_valide.gpkg")})["OUTPUT"]
if P.get("bassins_versants"):
    log("  Masque = bassins versants intersectant la zone pilote")
    bv = lancer("native:extractbylocation", {
        "INPUT": P["bassins_versants"], "PREDICATE": [0],
        "INTERSECT": zone, "OUTPUT": "TEMPORARY_OUTPUT"}, ())["OUTPUT"]
    masque = lancer("native:dissolve", {
        "INPUT": bv, "OUTPUT": "TEMPORARY_OUTPUT"}, ())["OUTPUT"]
else:
    log("  Masque = zone pilote + tampon de %s m" % P["tampon_m"])
    masque = lancer("native:buffer", {
        "INPUT": zone, "DISTANCE": float(P["tampon_m"]),
        "SEGMENTS": 8, "DISSOLVE": True, "OUTPUT": "TEMPORARY_OUTPUT"}, ())["OUTPUT"]
masque = lancer("native:fixgeometries", {
    "INPUT": masque, "OUTPUT": "TEMPORARY_OUTPUT"}, ())["OUTPUT"]
masque = lancer("native:reprojectlayer", {
    "INPUT": masque, "TARGET_CRS": L93,
    "OUTPUT": sortie("masque_calcul.gpkg")})["OUTPUT"]

n = QgsVectorLayer(masque, "masque", "ogr").featureCount()
if n < 1:
    raise RuntimeError("Masque vide : aucun bassin n'intersecte la zone pilote "
                       "(vérifier la couche du GPKG, les géométries, le SCR).")
log("  Masque OK (%d entité) -> masque_calcul.gpkg" % n)

# 1c. Découpe + Lambert 93 + rééchantillonnage
mnt = lancer("gdal:cliprasterbymasklayer", {
    "INPUT": mnt_source, "MASK": masque, "TARGET_CRS": L93,
    "CROP_TO_CUTLINE": True, "KEEP_RESOLUTION": False, "SET_RESOLUTION": True,
    "X_RESOLUTION": RES, "Y_RESOLUTION": RES, "NODATA": -99999,
    "EXTRA": "-r bilinear --config GDALWARP_IGNORE_BAD_CUTLINE YES",  # -tap déjà ajouté par QGIS
    "DATA_TYPE": 6,                                                   # Float32
    "OUTPUT": sortie("mnt_5m.tif")})["OUTPUT"]
log("  -> mnt_5m.tif")

# 1d. Lissage optionnel (raccords de dalles, rapport BRGM p. 29)
if float(P.get("lissage_rayon_m", 0) or 0) > 0:
    taille = int(2 * round(float(P["lissage_rayon_m"]) / RES) + 1)
    log("  Lissage moyenne mobile %d x %d mailles" % (taille, taille))
    mnt = lancer(algo_grass("r.neighbors"), {
        "input": mnt, "method": 0, "size": taille, "-c": True,
        "output": sortie("mnt_5m_lisse.tif"),
        "GRASS_REGION_PARAMETER": mnt,
        "GRASS_REGION_CELLSIZE_PARAMETER": RES}, ("output",))["output"]

# 1e. Ombrage
lancer("gdal:hillshade", {
    "INPUT": mnt, "BAND": 1, "Z_FACTOR": 2, "AZIMUTH": 315, "ALTITUDE": 45,
    "MULTIDIRECTIONAL": True, "OUTPUT": sortie("ombrage.tif")})

# ---------------------------------------------------------------------------
# 2. Pentes
# ---------------------------------------------------------------------------
log("2. Pentes")
pente = lancer("gdal:slope", {
    "INPUT": mnt, "BAND": 1, "SCALE": 1, "AS_PERCENT": True,
    "COMPUTE_EDGES": True, "OUTPUT": sortie("pente_pct.tif")})["OUTPUT"]

rang = lancer("native:reclassifybytable", {                    # rang 1..8, nodata 0
    "INPUT_RASTER": pente, "RASTER_BAND": 1, "TABLE": TABLE_RANG,
    "RANGE_BOUNDARIES": 1, "NO_DATA": 0, "NODATA_FOR_MISSING": True,
    "DATA_TYPE": 0, "OUTPUT": sortie("pente_rang.tif")})["OUTPUT"]

lancer("gdal:rastercalculator", {                              # codes MESALES bruts
    "INPUT_A": rang, "BAND_A": 1,
    "FORMULA": "choose(clip(A,1,8).astype(int)-1, %s)" % CODES_PENTE,
    "NO_DATA": 255, "RTYPE": 0, "OUTPUT": sortie("pente_classes.tif")})

# ---------------------------------------------------------------------------
# 3. Écoulements
# ---------------------------------------------------------------------------
log("3. Écoulements (r.watershed, MFD) - peut prendre plusieurs minutes")
ws = lancer(R_WATERSHED, {
    "elevation": mnt, "convergence": CONVERGENCE, "memory": MEMOIRE,
    "threshold": SEUIL_MAILLES, "-a": True,
    "accumulation": sortie("accumulation_mailles.tif"),
    "drainage": sortie("directions.tif"),
    "basin": sortie("bassins.tif"),
    "GRASS_REGION_PARAMETER": mnt,
    "GRASS_REGION_CELLSIZE_PARAMETER": RES},
    ("accumulation", "drainage", "basin"))
accu = ws["accumulation"]

lancer("gdal:rastercalculator", {                              # aire drainée (ha)
    "INPUT_A": accu, "BAND_A": 1,
    "FORMULA": "absolute(A) * %s" % HA_PAR_MAILLE,
    "NO_DATA": -1, "RTYPE": 5, "OUTPUT": sortie("aire_drainee_ha.tif")})

# Pente pondérée (Tableau 7) : <1 ha inchangée ; 1-20 ha +1 ; >20 ha +2
# plafond rang 7 (code 30) ; le rang 8 (> 75 %) reste 75
k = ("((absolute(B)*{h})>=1).astype(int) + ((absolute(B)*{h})>20).astype(int)"
     .format(h=HA_PAR_MAILLE))
f_rang = "where(A==8, 8, minimum(A + {k}, 7))".format(k=k)
lancer("gdal:rastercalculator", {
    "INPUT_A": rang, "BAND_A": 1, "INPUT_B": accu, "BAND_B": 1,
    "FORMULA": "choose(clip({r},1,8).astype(int)-1, {c})".format(r=f_rang, c=CODES_PENTE),
    "NO_DATA": 255, "RTYPE": 0, "OUTPUT": sortie("pente_ponderee.tif")})
log("  -> pente_ponderee.tif = couche relief pour l'arbre MESALES")

lancer("gdal:polygonize", {
    "INPUT": ws["basin"], "BAND": 1, "FIELD": "id_bassin",
    "OUTPUT": sortie("bassins.gpkg")})

# ---------------------------------------------------------------------------
# 4. Axes d'écoulement (dès seuil_axes_ha) + classes Tableau 7
#    classe "1-20 ha"  : axe de concentration du ruissellement
#    classe "> 20 ha"  : talweg principal
# ---------------------------------------------------------------------------
log("4. Axes d'écoulement (seuil %s ha = %d mailles)" % (SEUIL_AXES_HA, SEUIL_AXES))
axes = lancer(R_STREAM, {
    "elevation": mnt, "accumulation": accu, "threshold": SEUIL_AXES,
    "memory": MEMOIRE,
    "stream_raster": sortie("axes_ecoulement.tif"),
    "stream_vector": sortie("axes_ecoulement.gpkg"),
    "direction": sortie("directions_axes.tif"),
    "GRASS_OUTPUT_TYPE_PARAMETER": 2,          # export en LIGNES (auto = points)
    "GRASS_REGION_PARAMETER": mnt,
    "GRASS_REGION_CELLSIZE_PARAMETER": RES},
    ("stream_raster", "stream_vector"))["stream_vector"]

# Attributs : longueur, aire drainée à l'aval du tronçon, classe
couche = QgsVectorLayer(axes, "axes", "ogr")
pr = couche.dataProvider()
champs = [QgsField("long_m", QVariant.Double), QgsField("aire_ha", QVariant.Double),
          QgsField("classe", QVariant.String)]
pr.addAttributes([c for c in champs if couche.fields().indexOf(c.name()) < 0])
couche.updateFields()
iL, iA, iC = [couche.fields().indexOf(c) for c in ("long_m", "aire_ha", "classe")]
aire_couche = QgsRasterLayer(sortie("aire_drainee_ha.tif"), "aire")   # garder la couche
aire = aire_couche.dataProvider()
maj = {}
for ft in couche.getFeatures():
    g = ft.geometry()
    nv = g.constGet().nCoordinates()
    pt = g.vertexAt(max(nv - 2, 0))   # avant-dernier sommet : évite la confluence
    v, ok = aire.sample(QgsPointXY(pt.x(), pt.y()), 1)
    a = round(float(v), 2) if ok else None
    cl = None if a is None else ("> 20 ha" if a > 20 else "1-20 ha" if a >= 1 else "< 1 ha")
    maj[ft.id()] = {iL: round(g.length(), 1), iA: a, iC: cl}
pr.changeAttributeValues(maj)
log("  -> axes_ecoulement.gpkg : %d tronçons (champs long_m, aire_ha, classe)" % len(maj))
del couche, pr                                                   # libère le GPKG

# Talwegs = axes dont l'aire drainée dépasse seuil_talweg_ha
lancer("native:extractbyexpression", {
    "INPUT": axes, "EXPRESSION": '"aire_ha" > %s' % float(P["seuil_talweg_ha"]),
    "OUTPUT": sortie("talwegs.gpkg")})
log("  -> talwegs.gpkg (aire drainée > %s ha)" % P["seuil_talweg_ha"])

# ---------------------------------------------------------------------------
# 5. Statistiques par classe (Tableau 8 du rapport)
# ---------------------------------------------------------------------------
log("5. Statistiques")


def stats(chemin):
    ds = gdal.Open(chemin)
    a = ds.GetRasterBand(1).ReadAsArray()
    ds = None
    a = a[a != 255]
    n = a.size
    return [(int((a == c).sum()), 100.0 * (a == c).sum() / n if n else 0.0)
            for c in CODES_PENTE]


s_brut = stats(sortie("pente_classes.tif"))
s_pond = stats(sortie("pente_ponderee.tif"))
with open(sortie("stats_pentes.csv"), "w", encoding="utf-8-sig") as f:
    f.write("classe;code;surface_ha_brute;pct_brute;surface_ha_ponderee;pct_ponderee\n")
    for lib, code, b, p in zip(LIBELLES, CODES_PENTE, s_brut, s_pond):
        f.write("%s;%d;%.1f;%.1f;%.1f;%.1f\n" % (
            lib, code, b[0] * HA_PAR_MAILLE, b[1], p[0] * HA_PAR_MAILLE, p[1]))
log("  -> stats_pentes.csv (emprise de calcul, tampon compris)")

# ---------------------------------------------------------------------------
# 6. Jalon 3 (optionnel) : accumulation pondérée par l'aléa amont
# ---------------------------------------------------------------------------
if P.get("raster_poids_alea"):
    log("6. Accumulation pondérée par l'aléa")
    alea = lancer("gdal:warpreproject", {                       # aligné sur le MNT
        "INPUT": P["raster_poids_alea"], "TARGET_CRS": L93,
        "TARGET_RESOLUTION": RES, "RESAMPLING": 0,
        "TARGET_EXTENT": mnt, "TARGET_EXTENT_CRS": L93,
        "OUTPUT": sortie("alea_aligne.tif")})["OUTPUT"]
    lancer(R_WATERSHED, {
        "elevation": mnt, "flow": alea,
        "convergence": CONVERGENCE, "memory": MEMOIRE, "-a": True,
        "accumulation": sortie("accumulation_ponderee_alea.tif"),
        "GRASS_REGION_PARAMETER": mnt,
        "GRASS_REGION_CELLSIZE_PARAMETER": RES}, ("accumulation",))

# ---------------------------------------------------------------------------
# Chargement dans le projet
# ---------------------------------------------------------------------------
groupe = QgsProject.instance().layerTreeRoot().insertGroup(0, "Relief et hydro")
for fichier, nom in [
        ("talwegs.gpkg", "Talwegs (> %s ha)" % P["seuil_talweg_ha"]),
        ("axes_ecoulement.gpkg", "Axes d'écoulement (> %s ha)" % SEUIL_AXES_HA),
        ("bassins.gpkg", "Bassins versants"),
        ("pente_ponderee.tif", "Pente pondérée (MESALES)"),
        ("pente_classes.tif", "Pente en 8 classes"),
        ("aire_drainee_ha.tif", "Aire drainée (ha)"),
        ("accumulation_ponderee_alea.tif", "Accumulation pondérée aléa"),
        ("ombrage.tif", "Ombrage"),
        (os.path.basename(mnt), "MNT")]:
    if os.path.exists(sortie(fichier)):
        charger(sortie(fichier), nom, groupe)

log("Terminé. Résultats dans " + P["dossier_sortie"])
