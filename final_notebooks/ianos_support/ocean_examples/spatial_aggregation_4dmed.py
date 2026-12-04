"""Measure spatial aggregation loss on two consecutive native 4DMED fields.

No downloads. All outputs stay beside this script or in its data directory.
Spatial resolution means square side length in a local equal-area projection.
Four grid origins test alignment sensitivity. Ocean components disconnected
inside a tile remain separate. Temporal interpolation is not extra evidence.
"""

import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shapely
import xarray as xr
from pyproj import CRS as PyCRS, Geod, Transformer
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from scipy.spatial import cKDTree

from download_and_plot import ROOT, CRS, basemap, layer_heat, load_geometry


SCALES = [8, 12, 16, 20, 25, 30, 40, 50, 75, 100]
PHASES = [(0., 0.), (.5, 0.), (0., .5), (.5, .5)]
TIMES = np.array(["2020-09-17T12:00", "2020-09-18T12:00"], dtype="datetime64[ns]")
LOCAL_CRS = PyCRS.from_proj4("+proj=laea +lat_0=36 +lon_0=18 +datum=WGS84 +units=m")
# Operational information-loss tolerances, not instrument uncertainties or
# universal physical scales. Keep explicit so other tolerances can be explored.
TOLERANCES = {"core_surface_delta_rmse_C": .20,
              "worst_temperature_rmse_C": .30,
              "surface_delta_variance_retained_percent": 90.,
              "strong_cooling_recall_percent": 80.}


def mean_by_group(values, weights, groups, count):
    valid = np.isfinite(values)
    area = np.bincount(groups[valid], weights=weights[valid], minlength=count)
    total = np.bincount(groups[valid], weights=weights[valid] * values[valid], minlength=count)
    mean = np.divide(total, area, out=np.full(count, np.nan), where=area > 0)
    n = np.bincount(groups[valid], minlength=count)
    return mean, area, n


def weighted_quantile(values, weights, q):
    order = np.argsort(values)
    cumulative = (np.cumsum(weights[order]) - .5 * weights[order]) / weights.sum()
    return float(np.interp(q, cumulative, values[order]))


def rmse(a, b, weights, mask=None):
    valid = np.isfinite(a) & np.isfinite(b)
    if mask is not None:
        valid &= mask
    return float(np.sqrt(np.average((a[valid] - b[valid]) ** 2, weights=weights[valid])))


def ocean_groups(wet, x, y, side_km, phase):
    """Connected native ocean cells inside each projected tile; no land bridging."""
    side = side_km * 1000
    bx = np.floor(x / side - phase[0]).astype(int)
    by = np.floor(y / side - phase[1]).astype(int)
    ids = np.full(wet.shape, -1, dtype=int)
    ids[wet] = np.arange(wet.sum())
    right = wet[:, :-1] & wet[:, 1:] & (bx[:, :-1] == bx[:, 1:]) & (by[:, :-1] == by[:, 1:])
    down = wet[:-1] & wet[1:] & (bx[:-1] == bx[1:]) & (by[:-1] == by[1:])
    src = np.r_[ids[:, :-1][right], ids[:-1][down]]
    dst = np.r_[ids[:, 1:][right], ids[1:][down]]
    graph = coo_matrix((np.ones(len(src)), (src, dst)), shape=(wet.sum(), wet.sum())).tocsr()
    count, labels = connected_components(graph, directed=False)
    return count, labels, bx[wet], by[wet]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--core-rmse-tolerance", type=float, default=.20,
                        help="Acceptable extra RMSE (degC) in 24h surface change near the track; try .15 for a conservative comparison")
    parser.add_argument("--output-tag", default="", help="Optional suffix for figure and JSON, e.g. 12km, preserving previous results")
    args = parser.parse_args()
    if args.output_tag and not all(c.isalnum() or c in "_-" for c in args.output_tag):
        raise ValueError("Output tag must use letters, digits, underscores or hyphens")
    suffix = "_" + args.output_tag if args.output_tag else ""
    if args.core_rmse_tolerance <= 0:
        raise ValueError("Tolerance must be positive")
    TOLERANCES["core_surface_delta_rmse_C"] = args.core_rmse_tolerance
    with xr.open_dataset(ROOT / "data" / "ianos_temperature_daily_track.nc", engine="h5netcdf") as ds:
        native = ds.to.sel(time=TIMES).load()
    geometry = load_geometry()
    lon, lat = np.meshgrid(native.longitude, native.latitude)
    wet = shapely.contains_xy(geometry, lon, lat) & np.isfinite(native.sel(depth=1)).all("time").values
    to_xy = Transformer.from_crs("EPSG:4326", LOCAL_CRS, always_xy=True)
    to_lonlat = Transformer.from_crs(LOCAL_CRS, "EPSG:4326", always_xy=True)
    x, y = to_xy.transform(lon, lat)
    geod = Geod(ellps="WGS84")
    dlon = float(np.median(np.diff(native.longitude)))
    dlat = float(np.median(np.diff(native.latitude)))
    areas = np.array([abs(geod.polygon_area_perimeter(
        [-dlon/2, dlon/2, dlon/2, -dlon/2], [v-dlat/2, v-dlat/2, v+dlat/2, v+dlat/2])[0])
        for v in native.latitude.values])
    weights = np.broadcast_to(areas[:, None], wet.shape)[wet]
    data = native.values[:, :, wet].copy()
    # Identical spatial support for each depth across both dates.
    paired = np.isfinite(data).all(axis=0)
    data = np.where(paired[None], data, np.nan)
    z = native.depth.values
    surface_delta = data[1, 0] - data[0, 0]
    delta_mean = np.average(surface_delta, weights=weights)
    native_variance = np.average((surface_delta - delta_mean)**2, weights=weights)
    cold = surface_delta <= -1.

    track = pd.read_csv(ROOT.parent / "ianos.csv", parse_dates=["datetime_utc"])
    day = track.set_index("datetime_utc").loc["2020-09-17T12:00Z":"2020-09-18T12:00Z"]
    a, b = day.iloc[0], day.iloc[-1]
    net_km = geod.inv(a.longitude, a.latitude, b.longitude, b.latitude)[2] / 1000
    hourly = day.loc[day.index.minute == 0]
    hourly_km = geod.inv(hourly.longitude.values[:-1], hourly.latitude.values[:-1],
                         hourly.longitude.values[1:], hourly.latitude.values[1:])[2].sum() / 1000
    tx, ty = to_xy.transform(day.longitude.values, day.latitude.values)
    # Diagnostic core = cells within 50 km of a sampled centre during this day.
    # Distance uses local projection; NOT an assertion of the storm's impact radius.
    core_distance = cKDTree(np.column_stack([tx, ty])).query(np.column_stack([x[wet], y[wet]]))[0]
    core = core_distance <= 50000
    assert core.any() and cold.any()
    heat = layer_heat(native, 1, 50).values[:, wet]
    heat_delta = heat[1] - heat[0]
    complete = paired.all(axis=0)
    upper = z <= 78
    vertical_spacing = np.diff(z[upper])
    native_gradient = np.diff(data[:, upper][:, :, complete], axis=1) / vertical_spacing[None, :, None]
    entries, reconstructions, packages, curves = [], {}, {}, {}

    for scale in SCALES:
        for phase in PHASES:
            count, labels, bx, by = ocean_groups(wet, x, y, scale, phase)
            means = np.full((2, len(z), count), np.nan)
            std = np.full_like(means, np.nan)
            valid_area = np.zeros((len(z), count))
            valid_count = np.zeros((len(z), count), dtype=np.int32)
            for k in range(len(z)):
                for t in range(2):
                    means[t, k], area, n = mean_by_group(data[t, k], weights, labels, count)
                    variance, _, _ = mean_by_group((data[t, k] - means[t, k, labels])**2, weights, labels, count)
                    std[t, k] = np.sqrt(variance)
                valid_area[k], valid_count[k] = area, n
            reconstructed = means[:, :, labels]
            reconstructed_delta = reconstructed[1, 0] - reconstructed[0, 0]
            # Weighted integral conservation and variance partition are exact for
            # this piecewise-constant group projection on fixed paired support.
            np.testing.assert_allclose(np.average(reconstructed_delta, weights=weights), delta_mean, atol=1e-10)
            variance = np.average((reconstructed_delta - delta_mean)**2, weights=weights)
            err = rmse(surface_delta, reconstructed_delta, weights)
            np.testing.assert_allclose(native_variance, variance + err**2, rtol=1e-9, atol=1e-12)
            depth_rmse = np.array([[rmse(data[t, k], reconstructed[t, k], weights) for k in range(len(z))] for t in range(2)])
            delta_depth_rmse = np.array([rmse(data[1, k]-data[0, k], reconstructed[1, k]-reconstructed[0, k], weights) for k in range(len(z))])
            hmean, _, _ = mean_by_group(heat_delta, weights, labels, count)
            gradient = np.diff(reconstructed[:, upper][:, :, complete], axis=1) / vertical_spacing[None, :, None]
            gradient_mse_by_column = np.average((gradient-native_gradient)**2, weights=vertical_spacing, axis=1).mean(axis=0)
            strong_recon = reconstructed_delta <= -1.
            entry = {
                "side_km": scale, "phase_x": phase[0], "phase_y": phase[1], "aggregated_cells": count,
                "spatial_cell_reduction_factor": float(wet.sum()/count),
                "surface_delta_rmse_C": err,
                "core_surface_delta_rmse_C": rmse(surface_delta, reconstructed_delta, weights, core),
                "core_surface_delta_p95_abs_error_C": weighted_quantile(abs(surface_delta[core]-reconstructed_delta[core]), weights[core], .95),
                "worst_temperature_rmse_C": float(depth_rmse.max()),
                "worst_delta_temperature_rmse_C": float(delta_depth_rmse.max()),
                "surface_delta_variance_retained_percent": float(100*variance/native_variance),
                "strong_cooling_recall_percent": float(100*weights[cold & strong_recon].sum()/weights[cold].sum()),
                "strong_cooling_area_relative_error_percent": float(100*(weights[strong_recon].sum()/weights[cold].sum()-1)),
                "upper_heat_change_rmse_MJ_m2": rmse(heat_delta, hmean[labels], weights),
                "upper_gradient_rmse_C_per_m": float(np.sqrt(np.average(gradient_mse_by_column, weights=weights[complete]))),
                "depths_m": z.tolist(),
                "temperature_rmse_by_depth_worst_date_C": depth_rmse.max(axis=0).tolist(),
                "delta_temperature_rmse_by_depth_C": delta_depth_rmse.tolist(),
            }
            entries.append(entry)
            if phase == (0., 0.):
                reconstructions[scale] = reconstructed_delta
                curves[scale] = depth_rmse.max(axis=0)
                packages[scale] = (labels, means, std, valid_area, valid_count, bx, by)
        print(f"Completed {scale} km", flush=True)

    table = pd.DataFrame(entries)
    summaries = []
    for scale, group in table.groupby("side_km", sort=True):
        accepted = (group.core_surface_delta_rmse_C.max() <= TOLERANCES["core_surface_delta_rmse_C"]
                    and group.worst_temperature_rmse_C.max() <= TOLERANCES["worst_temperature_rmse_C"]
                    and group.surface_delta_variance_retained_percent.min() >= TOLERANCES["surface_delta_variance_retained_percent"]
                    and group.strong_cooling_recall_percent.min() >= TOLERANCES["strong_cooling_recall_percent"])
        summaries.append({"side_km": int(scale), "passes_all_origins": bool(accepted),
                          "cells_phase_zero": int(group.iloc[0].aggregated_cells),
                          "reduction_phase_zero": float(group.iloc[0].spatial_cell_reduction_factor),
                          "core_delta_rmse_worst_C": float(group.core_surface_delta_rmse_C.max()),
                          "temperature_rmse_worst_C": float(group.worst_temperature_rmse_C.max()),
                          "delta_variance_retained_min_percent": float(group.surface_delta_variance_retained_percent.min()),
                          "cold_recall_min_percent": float(group.strong_cooling_recall_percent.min())})
    passing = [row["side_km"] for row in summaries if row["passes_all_origins"]]
    selected = max(passing) if passing else min(SCALES)

    # Export an actual compact product: all vertical levels, two ORIGINAL times,
    # mean + within-cell standard deviation + sample count and valid area.
    labels, means, std, valid_area, valid_count, bx, by = packages[selected]
    count = means.shape[-1]
    # On a fixed paired support, aggregating the midnight interpolation must
    # equal interpolating the aggregated daily fields. It adds no time detail.
    for k in range(len(z)):
        midpoint, _, _ = mean_by_group(.5*data[0, k] + .5*data[1, k], weights, labels, count)
        np.testing.assert_allclose(midpoint, .5*means[0, k] + .5*means[1, k], atol=1e-10, equal_nan=True)
    centroid_x, _, _ = mean_by_group(x[wet], weights, labels, count)
    centroid_y, _, _ = mean_by_group(y[wet], weights, labels, count)
    centroid_lon, centroid_lat = to_lonlat.transform(centroid_x, centroid_y)
    packed = xr.Dataset({
        "temperature_mean": (("time", "depth", "cell"), means.astype("float32"), {"units": "degrees_C"}),
        "temperature_spatial_std": (("time", "depth", "cell"), std.astype("float32"), {"units": "degrees_C", "note": "Within-cell spatial spread, not measurement uncertainty"}),
        "native_cell_count": (("depth", "cell"), valid_count),
        "valid_ocean_area": (("depth", "cell"), valid_area.astype("float32"), {"units": "m2"}),
        "tile_x": ("cell", np.rint(mean_by_group(bx.astype(float), weights, labels, count)[0]).astype("int32")),
        "tile_y": ("cell", np.rint(mean_by_group(by.astype(float), weights, labels, count)[0]).astype("int32")),
    }, coords={"time": TIMES, "depth": z, "cell": np.arange(count),
               "longitude": ("cell", centroid_lon), "latitude": ("cell", centroid_lat)},
        attrs={"source": "Local 4DMED subset ianos_temperature_daily_track.nc",
               "aggregation": "Area-weighted mean over native cell centres in projected square tiles; separate disconnected wet components within tiles",
               "side_km": selected, "projection_wkt": LOCAL_CRS.to_wkt(), "phase_x": 0., "phase_y": 0.,
               "mask": "Inside fixed 200km Ianos buffer, valid surface at both dates, paired validity at each depth",
               "coverage_note": "Partial boundary and coastal tiles are retained. Valid area can vary with depth; profiles may have different horizontal support at different levels. Centroids represent valid surface support.",
               "selection_note": "Provisional scale selected using explicit information-loss tolerances on one 24h case, not validated on other events"})
    compact_path = ROOT / "data" / f"ianos_4dmed_aggregated_{selected}km_2020-09-17.nc"
    packed.to_netcdf(compact_path, engine="h5netcdf", encoding={v: {"zlib": True, "complevel": 4} for v in packed.data_vars})
    with xr.open_dataset(compact_path, engine="h5netcdf") as check:
        np.testing.assert_allclose(check.temperature_mean, means, rtol=1e-6, equal_nan=True)
        np.testing.assert_array_equal(check.time.values, TIMES)
        assert check.sizes["depth"] == 20
    # Reproducible reference size: same paired mask, float32 and compression level,
    # two times only; compare against the compact file including spread and counts.
    reference = xr.Dataset({"temperature": (("time", "depth", "point"), data.astype("float32"))},
                           coords={"time": TIMES, "depth": z, "longitude": ("point", lon[wet]), "latitude": ("point", lat[wet])})
    reference_path = ROOT / "data" / "ianos_4dmed_native_24h_reference.nc"
    reference.to_netcdf(reference_path, engine="h5netcdf", encoding={"temperature": {"zlib": True, "complevel": 4}})

    fig = plt.figure(figsize=(18, 11), layout="constrained")
    grid = fig.add_gridspec(2, 3)
    map_scales = [None, selected, 50, 100]
    for pos, scale in enumerate(map_scales):
        ax = fig.add_subplot(grid[pos//3, pos%3], projection=CRS)
        values = surface_delta if scale is None else reconstructions[scale]
        mapped = np.full(wet.shape, np.nan); mapped[wet] = values
        im = ax.pcolormesh(lon, lat, mapped, shading="auto", cmap="RdBu_r", vmin=-2, vmax=2, transform=CRS)
        basemap(ax, geometry, (day.longitude.values, day.latitude.values))
        ax.set_title("Griglia originale (~4 km)" if scale is None else f"Media in celle di lato {scale} km", fontsize=12)
        fig.colorbar(im, ax=ax, orientation="horizontal", shrink=.8, pad=.04, extend="both", label="Delta T a 1 m nelle 24 ore (°C)")
    ax = fig.add_subplot(grid[1, 1])
    for column, color, label in [("core_surface_delta_rmse_C", "#0b7795", "Errore ΔT a 1 m, vicino alla traccia"),
                                  ("worst_temperature_rmse_C", "#c06a20", "Errore T: profondità/data più penalizzata")]:
        groups = table.groupby("side_km")[column]
        ax.fill_between(SCALES, groups.min(), groups.max(), color=color, alpha=.2)
        ax.plot(SCALES, groups.mean(), "o-", color=color, label=label)
    ax.axhline(TOLERANCES["core_surface_delta_rmse_C"], color="#0b7795", ls=":", lw=.8)
    ax.axhline(.30, color="#c06a20", ls=":", lw=.8)
    ax.axvline(selected, color="gray", ls="--", lw=1)
    ax.set(xlabel="Lato delle celle aggregate (km)", ylabel="RMSE rispetto alla griglia originale (°C)", title="Perdita aggiuntiva dovuta all'aggregazione")
    ax.legend(fontsize=8); ax.grid(alpha=.2)
    ax = fig.add_subplot(grid[1, 2])
    for scale in sorted(set([12, selected, 25, 50, 100])):
        ax.plot(curves[scale], z, label=f"{scale} km")
    ax.set(xlabel="RMSE temperatura (°C)", ylabel="Profondità (m)", ylim=(153, 0), title="Dove perdiamo struttura verticale?\nPeggiore dei due campi originali; origine griglia fissa")
    ax.legend(); ax.grid(alpha=.2)
    fig.suptitle("Solo 4DMED | aggregazione spaziale: 17/09/2020 12 UTC → 18/09/2020 12 UTC\nStessa fascia, date e livelli; valori medi riportati sulle celle native per misurare la perdita", fontsize=16)
    fig.supxlabel("Lato ≠ raggio. Fasce colorate = quattro origini della griglia. Corridoio diagnostico vicino alla traccia: distanza ≤50 km dai centri di quel giorno.", fontsize=10)
    fig.savefig(ROOT / f"spatial_aggregation_comparison{suffix}.png", dpi=145); plt.close(fig)

    summary = {"source_times_utc": [str(t) for t in TIMES], "native_surface_cells": int(wet.sum()),
               "core_surface_cells": int(core.sum()), "day_net_displacement_km": float(net_km),
               "day_hourly_polyline_length_km": float(hourly_km),
               "track_note": "Net geodesic distance; hourly polyline is a separate approximate path length avoiding summing 5-minute jitter",
               "native_surface_delta_std_C": float(np.sqrt(native_variance)),
               "tolerances": TOLERANCES, "summaries": summaries, "experiments": entries,
               "selected_side_km": selected, "selection_passed": bool(passing),
               "selection_rule": "Largest tested side satisfying every tolerance for all four grid origins; if none pass, fallback to smallest, explicitly not passing",
               "compact_file": str(compact_path.relative_to(ROOT)), "compact_file_bytes": compact_path.stat().st_size,
               "native_reference_bytes": reference_path.stat().st_size,
               "actual_file_size_reduction_factor": reference_path.stat().st_size / compact_path.stat().st_size,
               "limitations": ["One 24-hour case; not universal scale or subdaily validation", "Errors are versus 4DMED, not ocean truth",
                               "Near-track diagnostic radius 50km is an analysis choice", "Centre-based tile assignment, not exact cell-polygon overlap",
                               "Partial coastal and boundary cells retained, area and counts saved", "Temporal interpolation cannot recover along-track evolution; it commutes with spatial averaging on fixed support"]}
    (ROOT / f"spatial_aggregation_results{suffix}.json").write_text(json.dumps(summary, indent=2, allow_nan=False)+"\n", encoding="utf-8")
    print(json.dumps({k: summary[k] for k in ["native_surface_cells", "day_net_displacement_km", "day_hourly_polyline_length_km", "selected_side_km", "compact_file_bytes", "actual_file_size_reduction_factor", "summaries"]}, indent=2))


if __name__ == "__main__":
    main()
