# %%
"""
Écoulement FD8 (Freeman, 1991) sur un MNT.

FD8 = "multiple flow direction" sur les 8 voisins : chaque cellule répartit
son eau entre TOUS ses voisins plus bas, proportionnellement à pente ** p
(p = 1.1 chez Freeman). À ne pas confondre avec D8, où toute l'eau part vers
le seul voisin de plus forte pente (FD8 tend vers D8 quand p -> infini).

Accumulation FD8 directe : une seule passe dans l'ordre amont -> aval,
qui donne la surface drainée de chaque cellule (comme Whitebox, SAGA...).
"""
import numpy as np
import rasterio
from pathlib import Path
import matplotlib.pyplot as plt
from matplotlib.colors import LightSource

# dem_path = Path("data/mnt/LHD_FXX_0501_6426_MNT_O_0M50_LAMB93_IGN69.tif")
dem_path = Path("data/zone_selec.tif")

# %%
with rasterio.open(dem_path) as src:
    dem = src.read(1).astype(np.float32)
    dem_transform = src.transform
    dem_nodata = src.nodata

# NoData -> NaN (les MNT IGN utilisent -99999)
if dem_nodata is not None:
    dem[dem == dem_nodata] = np.nan
dem[dem < -1000] = np.nan

nodata_mask = np.isnan(dem)
valid_mask = ~nodata_mask
n_rows, n_cols = dem.shape
res_x = abs(dem_transform.a)
res_y = abs(dem_transform.e)
cell_area = res_x * res_y

print("Dimensions :", n_rows, "x", n_cols)
print("Résolution X :", res_x)
print("Résolution Y :", res_y)

# %%
# --- Voisinage FD8 : les 8 voisins N, NE, E, SE, S, SO, O, NO ---
FD8_OFFSETS = [
    (-1, 0), (-1, 1), (0, 1), (1, 1),
    (1, 0), (1, -1), (0, -1), (-1, -1),
]
_diag = np.hypot(res_x, res_y)
FD8_DISTANCES = np.array([res_y, _diag, res_x, _diag, res_y, _diag, res_x, _diag])


def _slices(dr, dc, n_rows, n_cols):
    """Tranches (source, cible) pour décaler un raster de (dr, dc)."""
    r0, r1 = max(0, -dr), min(n_rows, n_rows - dr)
    c0, c1 = max(0, -dc), min(n_cols, n_cols - dc)
    src = (slice(r0, r1), slice(c0, c1))
    dst = (slice(r0 + dr, r1 + dr), slice(c0 + dc, c1 + dc))
    return src, dst


def compute_fd8_weights(dem, exponent=1.1):
    """
    Poids FD8 (Freeman, 1991) : fraction d'eau envoyée vers chaque voisin.

        w_k = max(pente_k, 0) ** exponent / somme_j max(pente_j, 0) ** exponent
        pente_k = (z_cellule - z_voisin_k) / distance_k

    Retourne :
      fd8_weights    : (8, rows, cols), somme sur l'axe 0 = 1 si la cellule a
                       au moins un voisin plus bas, 0 sinon
      has_downslope  : (rows, cols) booléen, True si la cellule évacue son eau
                       (False = puits ou zone plate)
    """
    n_rows, n_cols = dem.shape
    fd8_weights = np.zeros((8, n_rows, n_cols), dtype=np.float32)

    for k, (dr, dc) in enumerate(FD8_OFFSETS):
        # neighbor_elev[r, c] = dem[r + dr, c + dc] ; hors raster / NaN -> +inf
        neighbor_elev = np.full_like(dem, np.inf)
        src, dst = _slices(dr, dc, n_rows, n_cols)
        neighbor_elev[src] = dem[dst]
        neighbor_elev[np.isnan(neighbor_elev)] = np.inf

        slope = (dem - neighbor_elev) / FD8_DISTANCES[k]   # > 0 = voisin plus bas
        slope = np.where(slope > 0, slope, 0.0)            # NaN et -inf -> 0
        fd8_weights[k] = slope ** exponent

    weight_sum = fd8_weights.sum(axis=0)
    has_downslope = weight_sum > 0
    fd8_weights[:, has_downslope] /= weight_sum[has_downslope]

    return fd8_weights, has_downslope


def fd8_flow_accumulation(fd8_weights, valid_mask, runoff=None):
    """
    Accumulation FD8 directe (une seule passe, ordre topologique amont -> aval).

    Chaque cellule n'est traitée qu'une fois que TOUS ses donneurs amont l'ont
    été ; elle transmet alors son accumulation à ses receveurs selon les poids
    FD8. Résultat = régime permanent, sans itérations temporelles.

    runoff : apport local par cellule (défaut 1 -> accumulation en nombre de
             cellules ; multiplier par cell_area pour avoir des m²)

    Retourne l'accumulation (rows, cols), cellule elle-même comprise.
    """
    n_rows, n_cols = valid_mask.shape
    n_cells = n_rows * n_cols

    if runoff is None:
        runoff = np.ones((n_rows, n_cols), dtype=np.float64)
    accumulation = np.where(valid_mask, runoff, 0.0).astype(np.float64).ravel()

    weights_flat = fd8_weights.reshape(8, -1)
    flat_offsets = [dr * n_cols + dc for dr, dc in FD8_OFFSETS]

    # Nombre de donneurs amont de chaque cellule
    n_donors = np.zeros((n_rows, n_cols), dtype=np.int32)
    for k, (dr, dc) in enumerate(FD8_OFFSETS):
        src, dst = _slices(dr, dc, n_rows, n_cols)
        n_donors[dst] += (fd8_weights[k][src] > 0)
    n_donors = n_donors.ravel()

    # Départ : cellules sans donneur (crêtes, lignes de partage des eaux)
    ready = np.flatnonzero((n_donors == 0) & valid_mask.ravel())
    n_processed = 0

    while ready.size:
        n_processed += ready.size
        receivers_all = []
        for k in range(8):
            w = weights_flat[k, ready]
            sends = w > 0
            if not sends.any():
                continue
            donors = ready[sends]
            receivers = donors + flat_offsets[k]
            np.add.at(accumulation, receivers, accumulation[donors] * w[sends])
            np.add.at(n_donors, receivers, -1)
            receivers_all.append(receivers)

        if not receivers_all:
            break
        candidates = np.unique(np.concatenate(receivers_all))
        ready = candidates[n_donors[candidates] == 0]

    n_valid = int(valid_mask.sum())
    if n_processed != n_valid:
        print(f"Attention : {n_valid - n_processed} cellules non traitées")

    return accumulation.reshape(n_rows, n_cols)


def write_geotiff(array, out_path, description=None, nodata_value=-9999.0):
    """Écrit un tableau 2D (même grille que le MNT) en GeoTIFF float32."""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    data = np.asarray(array, dtype=np.float32).copy()
    if data.shape != (n_rows, n_cols):
        raise ValueError(
            f"Le tableau {data.shape} n'a pas la taille du MNT {(n_rows, n_cols)}"
        )
    data[nodata_mask | ~np.isfinite(data)] = nodata_value   # hors MNT -> NoData

    with rasterio.open(dem_path) as src:
        profile = src.profile.copy()          # CRS, transform, dimensions du MNT
    profile.update(
        driver="GTiff", dtype="float32", count=1,
        nodata=nodata_value, compress="deflate",
    )

    with rasterio.open(out_path, "w", **profile) as dst:
        dst.write(data, 1)
        if description:
            dst.set_band_description(1, description)

    print("Écrit :", out_path.resolve())


# %%
# --- Poids FD8 (calculés une seule fois) ---
fd8_exponent = 1.1   # Freeman (1991). Plus grand = plus concentré (-> D8 quand p -> inf)

fd8_weights, has_downslope = compute_fd8_weights(dem, exponent=fd8_exponent)
sink_mask = ~has_downslope & valid_mask          # puits et zones plates

n_receivers = (fd8_weights > 0).sum(axis=0).astype(np.float32)   # voisins aval
n_receivers[nodata_mask] = np.nan

print("Puits / zones plates           :", int(sink_mask.sum()))
print("Nombre moyen de receveurs FD8  :", float(np.nanmean(n_receivers[has_downslope])))

plt.figure(figsize=(8, 6))
plt.imshow(n_receivers, cmap="viridis", interpolation="nearest")
plt.colorbar(label="Nombre de receveurs FD8 (0 = puits / plat)")
plt.title("Divergence de l'écoulement FD8")
plt.show()

# --- Fond ombré (tout le MNT) ---
dem_filled = np.where(nodata_mask, np.nanmin(dem), dem)
hillshade = LightSource(azdeg=315, altdeg=45).hillshade(
    dem_filled, vert_exag=2, dx=res_x, dy=res_y
)

# %%
# =====================================================================
# ACCUMULATION FD8 DIRECTE (une seule passe)
# =====================================================================
fd8_acc_cells = fd8_flow_accumulation(fd8_weights, valid_mask)   # en cellules
fd8_acc_area = fd8_acc_cells * cell_area                         # en m²

fd8_acc_log = np.log10(np.where(valid_mask, fd8_acc_cells, np.nan))

fig, ax = plt.subplots(figsize=(9, 8))
ax.imshow(hillshade, cmap="gray", interpolation="nearest")
img = ax.imshow(
    fd8_acc_log, cmap="turbo", alpha=0.85, interpolation="nearest",
    vmin=0, vmax=np.nanpercentile(fd8_acc_log, 99.5),
)
fig.colorbar(img, ax=ax, label="log10(accumulation FD8, en cellules)")
ax.set_title(f"Accumulation FD8 directe (p={fd8_exponent})")
ax.set_axis_off()
plt.show()

# %%
# --- Exports GeoTIFF ---
export_dir = Path("data/fd8")

# Accumulation FD8 directe
write_geotiff(fd8_acc_cells, export_dir / "fd8_accumulation_cellules.tif",
              "accumulation FD8 directe (nombre de cellules)")
write_geotiff(fd8_acc_area, export_dir / "fd8_accumulation_m2.tif",
              "accumulation FD8 directe (surface drainée, m²)")
write_geotiff(np.log10(np.maximum(fd8_acc_cells, 1)),
              export_dir / "fd8_accumulation_log10.tif",
              "log10(accumulation FD8 directe, cellules)")

# Puits et zones plates : eau qui s'y accumule (l'eau ne va pas plus loin)
write_geotiff(np.where(sink_mask, fd8_acc_cells, 0.0),
              export_dir / "fd8_puits_accumulation.tif",
              "accumulation FD8 arrivant dans les puits / zones plates (cellules)")
write_geotiff(sink_mask.astype(np.float32),
              export_dir / "fd8_puits_masque.tif",
              "masque des puits et zones plates")



# %%
# %%
"""
Zones d'accumulation d'eau : complément au script FD8.

À exécuter APRÈS le script FD8, dans la même session (cellules # %%).
Il réutilise : dem, dem_transform, valid_mask, nodata_mask, n_rows, n_cols,
res_x, res_y, cell_area, FD8_OFFSETS, compute_fd8_weights,
fd8_flow_accumulation, write_geotiff, hillshade, fd8_exponent.

Trois indicateurs complémentaires :

 1. CUVETTES (dépressions fermées) : là où l'eau STAGNE.
    MNT rempli (reconstruction morphologique, équivalent au "fill" de
    Planchon & Darboux 2001) ; profondeur = MNT rempli - MNT.
    Pour chaque cuvette : surface, profondeur max, volume, bassin versant,
    et LAME D'EAU (mm) à ruisseler sur le bassin pour la remplir
    -> petite lame = cuvette qui se remplit vite = zone inondable/humide.

 2. FD8 CONTINU sur MNT conditionné (Priority-Flood + epsilon, Barnes 2014) :
    dans le script FD8, l'eau s'arrête dans chaque micro-puits LiDAR. Ici les
    cuvettes sont remplies avec une pente infime, l'eau les traverse et
    l'accumulation forme un réseau continu (comme Whitebox après "fill").

 3. TWI, indice topographique d'humidité (Beven & Kirkby, 1979)
        TWI = ln( a / tan(beta) )
    a = surface drainée par unité de largeur de contour (m²/m), beta = pente.
    Repère les zones durablement humides (grand bassin amont + faible pente),
    y compris hors cuvettes : bas de versant, fonds de vallon, replats.
"""
import csv
from pathlib import Path
import heapq
from collections import deque

import numpy as np
from scipy import ndimage
from skimage.morphology import reconstruction
import matplotlib.pyplot as plt

export_dir = Path("data/fd8")

# --- Paramètres (à ajuster selon le MNT) ---
min_depth = 0.10        # m : profondeur max minimale d'une cuvette retenue
                        #     (en dessous = bruit LiDAR, ornières, micro-relief)
min_area = 10.0         # m² : surface minimale d'une cuvette retenue
epsilon = 1e-5          # m : pente imposée dans les zones remplies (MNT conditionné)
tan_beta_min = 0.001    # pente minimale pour le TWI (évite la division par 0)
twi_percentile = 90     # TWI au-dessus de ce centile = zone humide (synthèse)
acc_axis_m2 = 5000.0    # m² : surface drainée au-delà de laquelle on parle
                        #      d'axe d'écoulement concentré (synthèse)


# %%
# =====================================================================
# FONCTIONS
# =====================================================================
def fill_depressions(dem):
    """
    Remplit toutes les dépressions fermées (MNT "hydrologiquement correct",
    sans pente imposée). L'eau peut sortir par le bord du raster et par
    les zones NoData.
    Reconstruction morphologique par érosion : rapide et vectorisée.
    """
    nan = np.isnan(dem)
    low = np.nanmin(dem) - 1.0
    mask = np.where(nan, low, dem).astype(np.float64)

    seed = np.full_like(mask, np.nanmax(dem))
    seed[0, :], seed[-1, :] = mask[0, :], mask[-1, :]
    seed[:, 0], seed[:, -1] = mask[:, 0], mask[:, -1]
    seed[nan] = low                       # le NoData sert d'exutoire

    filled = reconstruction(seed, mask, method="erosion",
                            footprint=np.ones((3, 3)))
    filled[nan] = np.nan
    return filled


def priority_flood_epsilon(dem, epsilon=1e-5):
    """
    Priority-Flood + epsilon (Barnes et al., 2014) : remplit les dépressions
    ET impose une pente infime (epsilon par cellule) dans les zones remplies
    et les plats, pour que chaque cellule ait un voisin aval.

    Boucle Python (heapq) : compter ~10-30 s par million de cellules.
    Retourne un MNT float64 (garder float64 : en float32 l'epsilon se perd).
    """
    rows, cols = dem.shape
    width = cols + 2
    z = np.full((rows + 2, width), np.nan)        # bordure de NaN = exutoire
    z[1:-1, 1:-1] = dem
    valid = ~np.isnan(z)

    # Graines : cellules valides touchant le bord ou une zone NoData
    touches_nan = np.zeros_like(valid)
    for dr, dc in FD8_OFFSETS:
        touches_nan[1:-1, 1:-1] |= ~valid[1 + dr:rows + 1 + dr, 1 + dc:cols + 1 + dc]
    seeds = np.flatnonzero(valid & touches_nan)

    offsets = [dr * width + dc for dr, dc in FD8_OFFSETS]
    zf = z.ravel().tolist()                        # listes Python = plus rapide
    closed = (~valid.ravel()).tolist()
    for s in seeds.tolist():
        closed[s] = True

    open_heap = [(zf[s], s) for s in seeds.tolist()]
    heapq.heapify(open_heap)
    pit = deque()

    while open_heap or pit:
        if pit:
            c = pit.popleft()
            zc = zf[c]
        else:
            zc, c = heapq.heappop(open_heap)
        z_min = zc + epsilon
        for o in offsets:
            n = c + o
            if closed[n]:
                continue
            closed[n] = True
            if zf[n] <= z_min:                     # cellule en creux / plat
                zf[n] = z_min
                pit.append(n)
            else:
                heapq.heappush(open_heap, (zf[n], n))

    out = np.array(zf, dtype=np.float64).reshape(rows + 2, width)[1:-1, 1:-1]
    out[np.isnan(dem)] = np.nan
    return out


def slope_tan(z, res_x, res_y, nodata_mask):
    """tan(pente) par différences centrées ; NoData remplacé par le plus proche
    voisin valide pour ne pas perdre les bords."""
    if nodata_mask.any():
        idx = ndimage.distance_transform_edt(
            nodata_mask, return_distances=False, return_indices=True)
        z = z[tuple(idx)]
    dz_dy, dz_dx = np.gradient(z, res_y, res_x)
    return np.hypot(dz_dx, dz_dy)


# %%
# =====================================================================
# 1. CUVETTES : où l'eau stagne
# =====================================================================
dem64 = dem.astype(np.float64)
dem_fill = fill_depressions(dem64)
depth = np.where(valid_mask, dem_fill - dem64, 0.0)

# Une cuvette = zone connexe remplie (profondeur > 0), gardée si assez
# profonde et assez grande. Les cuvettes emboîtées forment une seule cuvette
# (celle qui déborde à son point de débordement).
labels, n_labels = ndimage.label(depth > 1e-6, structure=np.ones((3, 3)))
ids = np.arange(1, n_labels + 1)

dep_area = ndimage.sum(np.ones_like(depth), labels, ids) * cell_area
dep_max_depth = ndimage.maximum(depth, labels, ids)
dep_volume = ndimage.sum(depth, labels, ids) * cell_area

keep = (dep_max_depth >= min_depth) & (dep_area >= min_area)
print(f"Cuvettes détectées : {n_labels}, retenues : {int(keep.sum())} "
      f"(profondeur >= {min_depth} m, surface >= {min_area} m²)")

# Renumérotation 1..N des cuvettes retenues (0 = pas de cuvette)
new_id = np.zeros(n_labels + 1, dtype=np.int32)
new_id[ids[keep]] = np.arange(1, int(keep.sum()) + 1)
dep_labels = new_id[labels]
dep_mask = dep_labels > 0
depth_kept = np.where(dep_mask, depth, 0.0)

# %%
# =====================================================================
# 2. FD8 CONTINU sur MNT conditionné
# =====================================================================
dem_cond = priority_flood_epsilon(dem64, epsilon=epsilon)

fd8_w_cond, has_down_cond = compute_fd8_weights(dem_cond, exponent=fd8_exponent)
acc_cond_cells = fd8_flow_accumulation(fd8_w_cond, valid_mask)
acc_cond_area = acc_cond_cells * cell_area

n_outlets = int((~has_down_cond & valid_mask).sum())
print("Exutoires restants (bords / NoData) :", n_outlets)

# Bassin versant de chaque cuvette = max de l'accumulation dans la cuvette
# (cellule par laquelle l'eau ressort une fois la cuvette pleine).
# Hypothèse : les cuvettes amont sont déjà pleines et débordent (cascade),
# donc c'est la valeur PESSIMISTE (bassin le plus grand).
n_dep = int(keep.sum())
dep_ids = np.arange(1, n_dep + 1)
if n_dep:
    d_area = ndimage.sum(np.ones_like(depth), dep_labels, dep_ids) * cell_area
    d_maxdepth = ndimage.maximum(depth, dep_labels, dep_ids)
    d_volume = ndimage.sum(depth, dep_labels, dep_ids) * cell_area
    d_catch = ndimage.maximum(acc_cond_area, dep_labels, dep_ids)
    d_fill_mm = d_volume / d_catch * 1000.0       # lame ruisselée pour remplir
    d_rc = ndimage.center_of_mass(np.ones_like(depth), dep_labels, dep_ids)
else:
    d_area = d_maxdepth = d_volume = d_catch = d_fill_mm = np.array([])
    d_rc = []

# Rasters "par cuvette" (valeur de la cuvette peinte sur toutes ses cellules)
lut_fill = np.concatenate([[np.nan], d_fill_mm])
lut_vol = np.concatenate([[np.nan], d_volume])
dep_fill_mm = lut_fill[dep_labels]
dep_volume_r = lut_vol[dep_labels]

# Tableau des cuvettes (triées par lame de remplissage croissante)
csv_path = export_dir / "cuvettes.csv"
csv_path.parent.mkdir(parents=True, exist_ok=True)
with open(csv_path, "w", newline="", encoding="utf-8") as f:
    w = csv.writer(f, delimiter=";")
    w.writerow(["id", "x", "y", "surface_m2", "profondeur_max_m", "volume_m3",
                "bassin_versant_m2", "lame_remplissage_mm"])
    for i in np.argsort(d_fill_mm):
        r, c = d_rc[i]
        x, y = dem_transform * (c + 0.5, r + 0.5)
        w.writerow([i + 1, f"{x:.2f}", f"{y:.2f}", f"{d_area[i]:.1f}",
                    f"{d_maxdepth[i]:.3f}", f"{d_volume[i]:.2f}",
                    f"{d_catch[i]:.1f}", f"{d_fill_mm[i]:.1f}"])
print("Écrit :", csv_path.resolve())

if n_dep:
    order = np.argsort(d_fill_mm)[:10]
    print("\nCuvettes qui se remplissent le plus vite :")
    print(" id  surface(m²)  prof.max(m)  volume(m³)  bassin(m²)  lame(mm)")
    for i in order:
        print(f"{i + 1:4d} {d_area[i]:11.1f} {d_maxdepth[i]:11.2f} "
              f"{d_volume[i]:11.2f} {d_catch[i]:11.0f} {d_fill_mm[i]:9.1f}")

# %%
# =====================================================================
# 3. TWI : zones durablement humides
# =====================================================================
tan_beta = np.maximum(slope_tan(dem_cond, res_x, res_y, nodata_mask), tan_beta_min)
sca = acc_cond_area / res_x            # surface drainée / largeur de contour (m²/m)
with np.errstate(divide="ignore"):            # NoData : accumulation = 0
    twi = np.where(valid_mask, np.log(sca / tan_beta), np.nan)
print("TWI : min %.1f / médiane %.1f / max %.1f"
      % (np.nanmin(twi), np.nanmedian(twi), np.nanmax(twi)))

# %%
# =====================================================================
# SYNTHÈSE : 0 = rien, 1 = humide (TWI élevé),
#            2 = axe d'écoulement concentré, 3 = cuvette (stagnation)
# =====================================================================
twi_threshold = np.nanpercentile(twi, twi_percentile)
synthesis = np.zeros((n_rows, n_cols), dtype=np.float32)
synthesis[twi >= twi_threshold] = 1
synthesis[acc_cond_area >= acc_axis_m2] = 2
synthesis[dep_mask] = 3
synthesis[nodata_mask] = np.nan

# %%
# --- Figures ---
fig, axes = plt.subplots(2, 2, figsize=(14, 12))

ax = axes[0, 0]
ax.imshow(hillshade, cmap="gray", interpolation="nearest")
im = ax.imshow(np.where(dep_mask, depth, np.nan), cmap="Blues",
               interpolation="nearest", vmin=0,
               vmax=np.nanpercentile(depth[dep_mask], 99) if n_dep else 1)
fig.colorbar(im, ax=ax, label="profondeur (m)", shrink=0.8)
ax.set_title(f"Cuvettes ({n_dep}) : profondeur d'eau une fois pleines")

ax = axes[0, 1]
ax.imshow(hillshade, cmap="gray", interpolation="nearest")
im = ax.imshow(dep_fill_mm, cmap="RdYlBu", interpolation="nearest",
               vmin=0, vmax=100)
fig.colorbar(im, ax=ax, label="lame ruisselée pour remplir (mm)", shrink=0.8)
ax.set_title("Vitesse de remplissage (rouge = se remplit vite)")

ax = axes[1, 0]
with np.errstate(divide="ignore"):
    acc_log = np.log10(np.where(valid_mask, acc_cond_cells, np.nan))
ax.imshow(hillshade, cmap="gray", interpolation="nearest")
im = ax.imshow(acc_log, cmap="turbo", alpha=0.85, interpolation="nearest",
               vmin=0, vmax=np.nanpercentile(acc_log, 99.5))
fig.colorbar(im, ax=ax, label="log10(accumulation, cellules)", shrink=0.8)
ax.set_title("FD8 continu (MNT conditionné)")

ax = axes[1, 1]
ax.imshow(hillshade, cmap="gray", interpolation="nearest")
im = ax.imshow(twi, cmap="YlGnBu", alpha=0.85, interpolation="nearest",
               vmin=np.nanpercentile(twi, 2), vmax=np.nanpercentile(twi, 99.5))
fig.colorbar(im, ax=ax, label="TWI", shrink=0.8)
ax.set_title("Indice topographique d'humidité (TWI)")

for ax in axes.ravel():
    ax.set_axis_off()
plt.tight_layout()
plt.show()

from matplotlib.colors import ListedColormap
fig, ax = plt.subplots(figsize=(9, 8))
ax.imshow(hillshade, cmap="gray", interpolation="nearest")
cmap = ListedColormap(["none", "#9ecae1", "#3182bd", "#08306b"])
im = ax.imshow(synthesis, cmap=cmap, vmin=-0.5, vmax=3.5,
               alpha=0.8, interpolation="nearest")
cb = fig.colorbar(im, ax=ax, ticks=[0, 1, 2, 3], shrink=0.8)
cb.ax.set_yticklabels(["-", f"humide (TWI > P{twi_percentile})",
                       f"axe d'écoulement (> {acc_axis_m2:.0f} m²)", "cuvette"])
ax.set_title("Synthèse des zones d'accumulation d'eau")
ax.set_axis_off()
plt.show()

# %%
# --- Exports GeoTIFF ---
write_geotiff(dem_fill, export_dir / "mnt_rempli.tif",
              "MNT rempli (dépressions comblées)")
write_geotiff(depth_kept, export_dir / "cuvettes_profondeur.tif",
              "profondeur d'eau des cuvettes pleines (m)")
write_geotiff(dep_labels, export_dir / "cuvettes_id.tif",
              "identifiant de cuvette (cf. cuvettes.csv), 0 = aucune")
write_geotiff(dep_volume_r, export_dir / "cuvettes_volume.tif",
              "volume de la cuvette (m³)")
write_geotiff(dep_fill_mm, export_dir / "cuvettes_lame_remplissage_mm.tif",
              "lame ruisselée sur le bassin pour remplir la cuvette (mm)")
write_geotiff(acc_cond_area, export_dir / "fd8_continu_accumulation_m2.tif",
              "accumulation FD8 sur MNT conditionné (m²)")
write_geotiff(twi, export_dir / "twi.tif",
              "indice topographique d'humidité ln(a/tan b)")
write_geotiff(synthesis, export_dir / "synthese_zones_eau.tif",
              "0 rien, 1 humide, 2 axe d'écoulement, 3 cuvette")
# %%