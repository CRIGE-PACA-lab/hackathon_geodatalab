"""
MESALES - classification de l'aléa érosion à partir de rasters déjà préparés.
GDAL + numpy uniquement : fonctionne dans la console Python de QGIS ou en Python standalone.

Entrées (chemins dans CONFIG) :
  couverture  : 4 rasters (1 par saison), classes 1,2,3,5,6,7,8,11,44,55
  battance    : classes 0..5     | erodibilite : classes 1..5
  pente       : codes pondérés (0,1,2,5,10,15,30,75)  OU  pente en %  (détection automatique)
  erosivite   : 4 rasters, classes Q 1..5  OU  valeurs ESDAC en MJ.mm/ha/h (détection automatique)
Le raster de pente sert de grille de référence ; les autres y sont recalés.
Sorties : alea_<saison>.tif, alea_annuel.tif (0 = non pertinent, 1..5 = très faible..très fort), 255 = nodata.
"""
import csv
from pathlib import Path
import numpy as np
from osgeo import gdal

gdal.UseExceptions()
SAISONS = ("hiver", "printemps", "ete", "automne")
COUV = (1, 2, 3, 5, 6, 7, 8, 11, 44, 55)
CODES_PENTE = np.array([0, 1, 2, 5, 10, 15, 30, 75])
RECLASS = {0: 0, 1: 1, 2: 2, 3: 3, 4: 4, 5: 5, 6: 5, 7: 5, 11: 0, 44: 0, 55: 0}  # 6-7 -> 5 : HYPOTHESE

CONFIG = {
    "arbre": r"C:\mesales\mesales_arbre.csv",
    "couverture": {s: rf"C:\mesales\rasters\couv_{s}.tif" for s in SAISONS},
    "battance": r"C:\mesales\rasters\battance.tif",
    "erodibilite": r"C:\mesales\rasters\erodibilite.tif",
    "pente": r"C:\mesales\rasters\pente_ponderee.tif",
    "erosivite": {s: rf"C:\mesales\rasters\erosivite_{s}.tif" for s in SAISONS},
    "sortie": r"C:\mesales\resultats",
    "intrinseque": True,  # calcule aussi l'aléa avec les terres cultivées en sol nu 3/3
}


def lire(path, ref=None, continu=False):
    """Lit un raster ; s'il diffère de la grille de référence, le recale (plus proche voisin ou bilinéaire)."""
    ds = gdal.Open(str(path))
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


def classifier(cfg):
    out = Path(cfg["sortie"]); out.mkdir(parents=True, exist_ok=True)
    pente, ds = lire(cfg["pente"])
    ref = dict(gt=ds.GetGeoTransform(), wkt=ds.GetProjection(), shape=pente.shape)
    pente = classer_pente(pente)
    bat, _ = lire(cfg["battance"], ref)
    ero, _ = lire(cfg["erodibilite"], ref)
    nodata = np.isnan(pente)
    bat = np.nan_to_num(bat, nan=0).clip(0, 5).astype(int)        # sans sol -> battance 0
    ero = np.nan_to_num(ero, nan=1).clip(1, 5).astype(int)
    lut = charger_arbre(cfg["arbre"])
    i_cov = np.full(256, len(COUV)); i_cov[list(COUV)] = np.arange(len(COUV))
    i_pen = np.zeros(76, int); i_pen[CODES_PENTE] = np.arange(len(CODES_PENTE))
    rc = np.zeros(256, np.uint8)
    for k, v in RECLASS.items():
        rc[k] = v
    i_pente = i_pen[np.nan_to_num(pente).astype(int)]

    scenarios = {"": False, "_intrinseque": True} if cfg.get("intrinseque") else {"": False}
    for suffixe, intrinseque in scenarios.items():
        annuel = np.zeros(pente.shape, np.uint8)
        for s in SAISONS:
            cov, _ = lire(cfg["couverture"][s], ref)
            q, _ = lire(cfg["erosivite"][s], ref, continu=True)
            cov = np.nan_to_num(cov).astype(int).clip(0, 255)
            if intrinseque:
                cov = np.where(np.isin(cov, (1, 2, 3, 5)), 1, cov)
            q = classer_erosivite(q)
            nodata_s = nodata | np.isnan(q)
            q = np.nan_to_num(q, nan=1).clip(1, 5).astype(int)
            alea = rc[lut[i_cov[cov], bat, i_pente, ero, q]]
            alea[nodata_s] = 0
            annuel = np.maximum(annuel, alea)
            ecrire(np.where(nodata_s, 255, alea).astype(np.uint8), out / f"alea_{s}{suffixe}.tif", ref)
        ecrire(np.where(nodata, 255, annuel).astype(np.uint8), out / f"alea_annuel{suffixe}.tif", ref)
        v = annuel[~nodata]
        print(f"alea_annuel{suffixe} :", {k: f"{(v == k).mean() * 100:.1f} %" for k in range(6)})
    print("Résultats :", out)


classifier(CONFIG)
