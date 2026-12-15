"""
MESALES adapté (pente renforcée) + fonction hydrologique des haies -> UN SEUL raster : aléa annuel.
GDAL + numpy uniquement : console Python de QGIS ou Python standalone.

1. Aléa saisonnier MESALES (arbre de décision + modulation de la pente), annuel = max des 4 saisons.
2. Haies découpées en segments (entre 2 sommets) ; pour chaque segment :
   - direction de plus grande pente lue sur le MNT lissé (moyenne à 25 m : évite l'effet du talus de la haie) ;
   - écart angulaire haie / pente  d = acos(|cos(az_haie - az_pente)|)  dans [0 ; 90°] ;
   - classe : perpendiculaire (d >= 67,5°), oblique (22,5-67,5°), parallèle (< 22,5°), sans objet (pente < 2 %).
3. Effet sur l'aléa : bande côté AVAL du segment, largeur selon la classe, aléa réduit de n classes (min 1).
   Les bandes qui se chevauchent prennent la réduction la plus forte (pas de cumul).
Sortie : <sortie>/alea_annuel.tif  (0 = non pertinent, 1..5 = très faible..très fort, 255 = nodata).
"""
import csv
from pathlib import Path
import numpy as np
from osgeo import gdal, ogr, osr

gdal.UseExceptions(); ogr.UseExceptions(); osr.UseExceptions()
SAISONS = ("hiver", "printemps", "ete", "automne")
COUV = (1, 2, 3, 5, 6, 7, 8, 11, 44, 55)
CODES_PENTE = np.array([0, 1, 2, 5, 10, 15, 30, 75])
RECLASS = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 5, 7: 5, 11: 0, 44: 0, 55: 0}  # 6-7 -> 5 : HYPOTHESE

D = Path(r"D:\HACKATHON\bergeracois\donnees")  # dossier du projet Hackathon.qgz
CONFIG = {
    "arbre": D / "mesales_arbre.csv",
    "couverture": {s: D / f"ocs_{s}.tif" for s in SAISONS},
    "battance": D / "Battance_raster.tif",
    "erodibilite": D / "Erodibilite_raster.tif",
    "pente": D / "pente_ponderee.tif",
    "erosivite": {"hiver": D / "erosite_hiver.tif", "printemps": D / "erosivite_printemps.tif",
                  "ete": D / "erosivite_ete.tif", "automne": D / "erosivite_automne.tif"},
    "srs_defaut": "EPSG:2154",  # SCR attribué aux rasters qui n'en déclarent pas (érosivité)
    # Nomenclature OCS Bergeracois (1..10) -> classe de couverture MESALES. None = rasters déjà en codes MESALES.
    "ocs": {1: 1,    # Sol nu                         -> sol nu 3/3 (Tableau 3 : 111 -> 1)
            2: 5,    # Jeune pousse (couvert moyen)   -> semi-couvert (222 -> 5)
            3: 5,    # Cultures matures (couvert fort)-> couvert (333 -> 5)
            4: 1,    # Autres formations ligneuses    -> vignes/vergers = cultures permanentes (Tableau 5 : 22x -> 1)
            5: 6,    # Espaces naturels dégradés      -> 6
            6: 7,    # Prairies / fourrage            -> 7
            7: 8,    # Forêts                         -> 8
            8: 6,    # Artificiel non imperméable     -> HYPOTHESE : espace dégradé (calculé)
            9: 11,   # Artificiel imperméable         -> 11 (non érodable -> aléa 0)
            10: 55}, # Zones humides, eau             -> 55 (insensible -> aléa 0)
    "sortie": D.parent / "alea_haie",
    # --- Haies ---
    "mnt": D.parent / "mnt" / "mnt.tif",   # A RENSEIGNER : MNT ayant servi à la pente pondérée
    "haies": D / "HAIE.gpkg", "couche_haies": "extrait_localisation",
    "resolution_exposition_m": 25,         # lissage du MNT pour la direction de pente
    "pente_min_pct": 2,                    # en dessous : orientation sans objet (eau stagnante)
    # classe : (réduction de l'aléa en nb de classes, largeur de la bande aval en m)
    "effet_haies": {"perpendiculaire": (2, 50), "oblique": (1, 25), "parallele": (0, 0)},
    "emprise_haie_alea_1": True,           # pixels sous la haie (couvert ligneux) -> aléa 1
    # Renforcement de la pente (écart à MESALES standard ; None = MESALES pur).
    # Appliqué sur la pente PONDÉRÉE : un talweg plat qui draine > 20 ha reste en code >= 2,
    # donc le ruissellement concentré est conservé ; seules les surfaces planes non drainées sont plafonnées.
    # code pente : (bonus, plafond) -> aléa = min(aléa + bonus, plafond)
    "modulation_pente": {0: (0, 1),    # 0-1 %   : eau stagnante -> très faible au plus
                         1: (0, 2),    # 1-2 %   : faible au plus
                         2: (0, 3),    # 2-5 %   : moyen au plus
                         5: (0, 5),    # 5-10 %  : inchangé
                         10: (0, 5),   # 10-15 % : inchangé
                         15: (1, 5),   # 15-30 % : +1 classe
                         30: (1, 5),   # 30-75 % : +1 classe
                         75: (1, 5)},  # > 75 %  : +1 classe
}


def lire(path, ref=None, continu=False, srs_defaut=None):
    """Lit un raster ; s'il diffère de la grille de référence, le recale (plus proche voisin ou bilinéaire)."""
    ds = gdal.Open(str(path))
    if not ds.GetProjection() and srs_defaut:
        print(f"  {Path(path).name} : pas de SCR déclaré -> {srs_defaut} attribué")
        ds = gdal.Translate("", ds, format="MEM", outputSRS=srs_defaut)
    if ref is not None and (ds.GetGeoTransform() != ref["gt"] or (ds.RasterXSize, ds.RasterYSize) != ref["shape"][::-1]):
        gt, (h, w) = ref["gt"], ref["shape"]
        ds = gdal.Warp("", ds, format="MEM", dstSRS=ref["wkt"], width=w, height=h,
                       outputBounds=(gt[0], gt[3] + h * gt[5], gt[0] + w * gt[1], gt[3]),
                       resampleAlg="bilinear" if continu else "near")
    b = ds.GetRasterBand(1)
    arr, nd = b.ReadAsArray().astype("float64"), b.GetNoDataValue()
    valide = np.isfinite(arr) & (arr != nd if nd is not None else True)
    return np.where(valide, arr, np.nan), ds


def charger_arbre(path):
    """Table 5D [couverture, battance, code pente, érodibilité, Q] -> sortie brute de l'arbre (0..7, 11, 44, 55)."""
    with open(path, newline="", encoding="utf-8") as f:
        regles = [{k: int(v) for k, v in r.items()} for r in csv.DictReader(f, delimiter=";")]
    lut = np.zeros((len(COUV) + 1, 6, len(CODES_PENTE), 6, 6), np.uint8)
    for ic, c in enumerate(COUV):
        for b in range(6):
            for ip, p in enumerate(CODES_PENTE):
                for e in range(1, 6):
                    m = [r for r in regles if r["couverture"] == c and r["battance_min"] <= b <= r["battance_max"]
                         and r["pente_inf"] <= p < r["pente_sup"] and r["erod_min"] <= e <= r["erod_max"]]
                    if len(m) != 1:
                        raise ValueError(f"Arbre incomplet/ambigu : couv={c} bat={b} pente={p} erod={e}")
                    lut[ic, b, ip, e, 1:] = [m[0][f"Q{i}"] for i in range(1, 6)]
    return lut


def classer_pente(p):
    """Codes pondérés conservés ; sinon pente % -> 8 codes (sans pondération par l'aire drainée)."""
    vals = np.unique(p[np.isfinite(p)])
    if np.isin(vals, CODES_PENTE).all():
        return p
    print("  pente en % détectée -> classement en 8 codes (ATTENTION : pas de pondération par l'aire drainée)")
    return CODES_PENTE[np.digitize(np.nan_to_num(p), [1, 2, 5, 10, 15, 30, 75])].astype("float64")


def classer_erosivite(r):
    """Classes Q conservées ; sinon valeurs ESDAC -> Q1..Q5 (Chabert 2019)."""
    if np.nanmax(r) <= 5 and np.isin(np.unique(r[np.isfinite(r)]), (1, 2, 3, 4, 5)).all():
        return r
    return (np.digitize(np.nan_to_num(r), [100, 300, 700, 1000]) + 1).astype("float64")


def ecrire(arr, path, ref):
    drv = gdal.GetDriverByName("GTiff")
    ds = drv.Create(str(path), ref["shape"][1], ref["shape"][0], 1, gdal.GDT_Byte,
                    options=["COMPRESS=DEFLATE", "TILED=YES"])
    ds.SetGeoTransform(ref["gt"]); ds.SetProjection(ref["wkt"])
    b = ds.GetRasterBand(1); b.WriteArray(arr); b.SetNoDataValue(255)
    ds = None


def alea_annuel(cfg):
    """Étape 1 : aléa MESALES annuel (max des 4 saisons), modulation de la pente incluse."""
    pente, ds = lire(cfg["pente"])
    ref = dict(gt=ds.GetGeoTransform(), wkt=ds.GetProjection(), shape=pente.shape)
    pente, srs = classer_pente(pente), cfg.get("srs_defaut")
    bat = np.nan_to_num(lire(cfg["battance"], ref, srs_defaut=srs)[0], nan=0).clip(0, 5).astype(int)
    ero = np.nan_to_num(lire(cfg["erodibilite"], ref, srs_defaut=srs)[0], nan=1).clip(1, 5).astype(int)
    nodata = np.isnan(pente)
    code_pente = np.nan_to_num(pente).astype(int)
    lut = charger_arbre(cfg["arbre"])
    i_cov = np.full(256, len(COUV)); i_cov[list(COUV)] = np.arange(len(COUV))
    i_pen = np.zeros(76, int); i_pen[CODES_PENTE] = np.arange(len(CODES_PENTE))
    rc = np.zeros(256, np.uint8)
    for k, v in RECLASS.items():
        rc[k] = v
    bonus, plafond = np.zeros(76, int), np.full(76, 5)
    for c, (b, p) in (cfg.get("modulation_pente") or {}).items():
        bonus[c], plafond[c] = b, p
    remap = np.arange(256)
    if cfg.get("ocs"):
        remap[:] = 0
        for k, v in cfg["ocs"].items():
            remap[k] = v

    annuel = np.zeros(pente.shape, np.uint8)
    for s in SAISONS:
        cov = lire(cfg["couverture"][s], ref, srs_defaut=srs)[0]
        q = lire(cfg["erosivite"][s], ref, continu=True, srs_defaut=srs)[0]
        nodata |= np.isnan(q) | np.isnan(cov)
        cov = remap[np.nan_to_num(cov).astype(int).clip(0, 255)]
        q = np.nan_to_num(classer_erosivite(q), nan=1).clip(1, 5).astype(int)
        a = rc[lut[i_cov[cov], bat, i_pen[code_pente], ero, q]].astype(int)
        a = np.where(a > 0, np.minimum(a + bonus[code_pente], plafond[code_pente]), 0)
        annuel = np.maximum(annuel, a.astype(np.uint8))
    annuel[nodata] = 0
    return annuel, nodata, ref


def direction_pente(cfg, ref):
    """Vecteur de plus grande pente descendante (est, nord) et pente %, sur le MNT moyenné à 25 m."""
    if not Path(cfg["mnt"]).exists():
        raise FileNotFoundError(f"MNT introuvable : {cfg['mnt']} -> renseigner CONFIG['mnt']")
    gt, (h, w), r = ref["gt"], ref["shape"], cfg["resolution_exposition_m"]
    ds = gdal.Warp("", str(cfg["mnt"]), format="MEM", dstSRS=ref["wkt"], xRes=r, yRes=r, resampleAlg="average",
                   outputBounds=(gt[0], gt[3] + h * gt[5], gt[0] + w * gt[1], gt[3]))
    b = ds.GetRasterBand(1)
    z, nd = b.ReadAsArray().astype("float64"), b.GetNoDataValue()
    if nd is not None:
        z[z == nd] = np.nan
    d_row, d_col = np.gradient(z, r)                  # lignes vers le sud
    return dict(gt=ds.GetGeoTransform(), ex=-d_col, ny=d_row)  # descente : -dz/dx ; -dz/dnord = +d_row


def segments_haies(cfg, ref):
    """Toutes les haies découpées en segments entre sommets successifs -> tableaux x0, y0, x1, y1."""
    src = ogr.Open(str(cfg["haies"]))
    lyr = src.GetLayerByName(cfg["couche_haies"]) if cfg.get("couche_haies") else src.GetLayer(0)
    cible = osr.SpatialReference(wkt=ref["wkt"]); cible.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
    s_src = lyr.GetSpatialRef()
    tr = None
    if s_src is not None and not s_src.IsSame(cible):
        s_src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
        tr = osr.CoordinateTransformation(s_src, cible)
    deb, fin = [], []
    for f in lyr:
        g = f.GetGeometryRef()
        if g is None:
            continue
        g = g.Clone()
        if tr:
            g.Transform(tr)
        parts = [g.GetGeometryRef(i) for i in range(g.GetGeometryCount())] if g.GetGeometryCount() else [g]
        for p in parts:
            pts = np.array(p.GetPoints() or [])[:, :2] if p.GetPointCount() > 1 else None
            if pts is not None:
                deb.append(pts[:-1]); fin.append(pts[1:])
    deb, fin = np.vstack(deb), np.vstack(fin)
    ok = np.hypot(*(fin - deb).T) > 0
    return deb[ok], fin[ok]


CLASSES_HAIES = ("sans objet", "parallele", "oblique", "perpendiculaire")


def classer_haies(cfg, ref):
    """Segments de haies + classe d'orientation (0 sans objet, 1 parallèle, 2 oblique, 3 perpendiculaire)."""
    p0, p1 = segments_haies(cfg, ref)
    dp = direction_pente(cfg, ref)
    u = p1 - p0
    L = np.hypot(u[:, 0], u[:, 1])
    m = (p0 + p1) / 2
    g = dp["gt"]
    col = ((m[:, 0] - g[0]) / g[1]).astype(int); row = ((m[:, 1] - g[3]) / g[5]).astype(int)
    dans = (row >= 0) & (row < dp["ex"].shape[0]) & (col >= 0) & (col < dp["ex"].shape[1])
    row, col = row.clip(0, dp["ex"].shape[0] - 1), col.clip(0, dp["ex"].shape[1] - 1)
    gx, gy = np.where(dans, dp["ex"][row, col], np.nan), np.where(dans, dp["ny"][row, col], np.nan)
    pente_pct = np.hypot(gx, gy) * 100
    cos = np.abs(u[:, 0] * gx + u[:, 1] * gy) / (L * np.hypot(gx, gy))
    delta = np.degrees(np.arccos(np.clip(np.nan_to_num(cos), 0, 1)))
    cl = np.select([~(pente_pct >= cfg["pente_min_pct"]), delta >= 67.5, delta >= 22.5], [0, 3, 2], 1)
    return p0, p1, u, L, gx, gy, cl


def effet_haies(cfg, ref):
    """Classe chaque segment (orientation / pente) et rasterise la réduction d'aléa sur la bande aval."""
    p0, p1, u, L, gx, gy, cl = classer_haies(cfg, ref)
    classes = CLASSES_HAIES
    reduc = np.zeros(4, int); larg = np.zeros(4)
    for i, nom in enumerate(classes[1:], 1):
        reduc[i], larg[i] = cfg["effet_haies"].get(nom, (0, 0))
    for i, nom in enumerate(classes):
        print(f"  haies {nom:16s}: {L[cl == i].sum() / 1000:8.1f} km ({(cl == i).sum()} segments)")

    # Bande aval : normale au segment orientée dans le sens de la descente
    n = np.column_stack([-u[:, 1], u[:, 0]]) / L[:, None]
    n *= np.where(n[:, 0] * gx + n[:, 1] * gy < 0, -1, 1)[:, None]
    w = larg[cl][:, None]
    q0, q1, q2, q3 = p0, p1, p1 + n * w, p0 + n * w

    (h, wid), gt = ref["shape"], ref["gt"]
    drv = gdal.GetDriverByName("MEM")
    r_red = drv.Create("", wid, h, 1, gdal.GDT_Byte); r_red.SetGeoTransform(gt); r_red.SetProjection(ref["wkt"])
    r_emp = drv.Create("", wid, h, 1, gdal.GDT_Byte); r_emp.SetGeoTransform(gt); r_emp.SetProjection(ref["wkt"])
    srs = osr.SpatialReference(wkt=ref["wkt"])
    vds = ogr.GetDriverByName("Memory").CreateDataSource("")
    poly = vds.CreateLayer("bandes", srs, ogr.wkbPolygon); poly.CreateField(ogr.FieldDefn("red", ogr.OFTInteger))
    lig = vds.CreateLayer("haies", srs, ogr.wkbLineString)
    for i in np.argsort(reduc[cl], kind="stable"):  # la réduction la plus forte est gravée en dernier
        if reduc[cl[i]] > 0:
            f = ogr.Feature(poly.GetLayerDefn()); f.SetField("red", int(reduc[cl[i]]))
            ring = ogr.Geometry(ogr.wkbLinearRing)
            for pt in (q0[i], q1[i], q2[i], q3[i], q0[i]):
                ring.AddPoint_2D(*map(float, pt))
            pg = ogr.Geometry(ogr.wkbPolygon); pg.AddGeometry(ring); f.SetGeometry(pg); poly.CreateFeature(f)
        f = ogr.Feature(lig.GetLayerDefn()); ls = ogr.Geometry(ogr.wkbLineString)
        ls.AddPoint_2D(*map(float, p0[i])); ls.AddPoint_2D(*map(float, p1[i])); f.SetGeometry(ls); lig.CreateFeature(f)
    gdal.RasterizeLayer(r_red, [1], poly, options=["ATTRIBUTE=red"])
    gdal.RasterizeLayer(r_emp, [1], lig, burn_values=[1], options=["ALL_TOUCHED=TRUE"])
    return r_red.ReadAsArray().astype(int), r_emp.ReadAsArray().astype(bool)


def run(cfg):
    out = Path(cfg["sortie"]); out.mkdir(parents=True, exist_ok=True)
    print("1/3 Aléa MESALES annuel")
    annuel, nodata, ref = alea_annuel(cfg)
    avant = annuel.copy()
    print("2/3 Fonction hydrologique des haies")
    red, emprise = effet_haies(cfg, ref)
    m = annuel > 0
    annuel[m] = np.maximum(annuel[m].astype(int) - red[m], 1)
    if cfg.get("emprise_haie_alea_1"):
        annuel[m & emprise] = 1
    print("3/3 Écriture")
    ecrire(np.where(nodata, 255, annuel).astype(np.uint8), out / "alea_annuel.tif", ref)
    v0, v1 = avant[~nodata], annuel[~nodata]
    print("  sans haies :", {k: f"{(v0 == k).mean() * 100:.1f} %" for k in range(6)})
    print("  avec haies :", {k: f"{(v1 == k).mean() * 100:.1f} %" for k in range(6)})
    print(f"  pixels dont l'aléa baisse grâce aux haies : {(v1 < v0).mean() * 100:.1f} %")
    print("Résultat :", out / "alea_annuel.tif")


if not globals().get("_IMPORT_SEUL"):  # rapport_impact_haies.py charge les fonctions sans lancer le calcul
    run(CONFIG)
