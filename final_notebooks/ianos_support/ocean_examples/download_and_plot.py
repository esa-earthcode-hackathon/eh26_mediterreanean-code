"""Download a small 4DMED example for Ianos and plot temperature / estimated heat."""

import argparse
import csv
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as path_effects
import numpy as np
import requests
import shapely
import xarray as xr
from shapely.geometry import shape
from shapely.ops import unary_union


ROOT = Path(__file__).resolve().parent
COLLECTION = "4dmed-t-s-geo-150"
CATALOG = "https://eoapi.workspace.earthcode.eox.at/stac"
DATES = ["2020-09-13", "2020-09-16", "2020-09-19"]
RHO = 1025.0  # kg/m3: constant reference density (approximation)
CP = 3990.0  # J/(kg K): constant heat capacity (approximation)
REFERENCE_C = 0.0
CRS = ccrs.PlateCarree()


def get_json(url):
    response = requests.get(url, timeout=90)
    response.raise_for_status()
    return response.json()


def save_json(path, value):
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def load_geometry():
    path = ROOT.parent / "ianos_buffer_200km.geojson"
    if path.exists():
        features = json.loads(path.read_text(encoding="utf-8"))["features"]
        return unary_union([shape(feature["geometry"]) for feature in features])
    # The GeoJSON may be untracked in the user's working tree. Regenerate it
    # in memory from the tracked CSV, without changing or staging other files.
    import sys
    sys.path.insert(0, str(ROOT.parent))
    from track_buffer import _build_buffer
    _, area, _ = _build_buffer(ROOT.parent / "ianos.csv", 200.0, None)
    return unary_union([shape(feature["geometry"]) for feature in area["features"]])


def download_sample(geometry, offline=False):
    path = ROOT / "data" / "ianos_temperature_3days.nc"
    if path.exists():
        print(f"Using local sample: {path}", flush=True)
        return xr.load_dataset(path, engine="h5netcdf")
    if offline:
        raise FileNotFoundError(f"Local sample missing: {path}; run once without --offline.")
    item = get_json(f"{CATALOG}/collections/{COLLECTION}/items?limit=1")["features"][0]
    url = item["assets"]["data"]["href"]
    save_json(ROOT / "source_stac_item.json", item)
    save_json(ROOT / "source_zarr_metadata.json", get_json(url.rstrip("/") + "/zarr.json"))
    print(f"Opening {url}", flush=True)
    source = xr.open_zarr(url, consolidated=True)
    if source.to.attrs.get("units") != "degrees_C":
        raise ValueError(f"Unexpected temperature units: {source.to.attrs}")
    requested = np.array([date + "T12:00:00" for date in DATES], dtype="datetime64[ns]")
    west, south, east, north = geometry.bounds
    # Exact daily timestamps: never silently replace a missing date with a neighbour.
    subset = source[["to"]].sel(
        time=requested, longitude=slice(west - 0.25, east + 0.25),
        latitude=slice(south - 0.25, north + 0.25),
    )
    print(f"Loading {dict(subset.sizes)}; approximately 81 MB compressed source chunks.", flush=True)
    # One task at a time bounds peak memory for the coarse source chunks.
    subset.load(scheduler="single-threaded")
    subset.attrs.update({
        "source_collection": COLLECTION, "source_url": url,
        "source_catalog": CATALOG, "source_license": "CC-BY-4.0",
        "downloaded_utc": datetime.now(timezone.utc).isoformat(),
        "subset_description": "Three Ianos dates; 200 km buffer bounding box plus 0.25 degree margin",
        "metadata_note": "Original global ARMOR3D/GLO and coordinate step=0.25 attributes are retained; actual grid is ~1/24 degree; confirm upstream provenance before publication.",
    })
    # Strip source Zarr encodings; preserve decoded numeric values and CF attributes.
    for variable in subset.variables.values():
        variable.encoding = {}
    path.parent.mkdir(parents=True, exist_ok=True)
    subset.to_netcdf(path, engine="h5netcdf", encoding={
        "to": {"zlib": True, "complevel": 4, "dtype": "float32", "_FillValue": np.nan},
    })
    source.close()
    print(f"Saved {path.stat().st_size / 1e6:.2f} MB", flush=True)
    return xr.load_dataset(path, engine="h5netcdf")


def layer_heat(temperature, top, bottom):
    """Approximate heat per unit area relative to 0 C, without filling missing data."""
    depths = temperature.depth.values.astype(float)
    if top < depths.min() or bottom > depths.max() or bottom <= top:
        raise ValueError("Layer bounds must lie inside the sampled depth interval.")
    levels = np.unique(np.r_[top, depths[(depths > top) & (depths < bottom)], bottom])
    # Interpolate just the boundary levels; no extrapolation to 0 m or below 153 m.
    profile = temperature.interp(depth=levels)
    complete = profile.notnull().all("depth")
    heat = (RHO * CP * (profile - REFERENCE_C)).integrate("depth").where(complete) / 1e6
    heat.attrs = {
        "units": "MJ m-2", "long_name": f"Approximate heat content {top:g}-{bottom:g} m relative to 0 degC",
        "method": "rho_ref * cp_ref * integral(T - 0 degC) dz; linear interpolation; trapezoidal integration",
        "rho_ref_kg_m3": RHO, "cp_ref_J_kg_K": CP,
        "top_m": float(top), "bottom_m": float(bottom), "temperature_reference_degC": REFERENCE_C,
        "caveat": "Derived constant-property estimate, not a native 4DMED field, TEOS-10 enthalpy, or heat flux",
    }
    return heat


def derive(sample, geometry):
    x, y = np.meshgrid(sample.longitude, sample.latitude)
    inside = xr.DataArray(shapely.contains_xy(geometry, x, y),
                          coords={"latitude": sample.latitude, "longitude": sample.longitude},
                          dims=("latitude", "longitude"))
    result = xr.Dataset({"inside_buffer": inside.astype("int8")})
    result.inside_buffer.attrs = {"long_name": "Grid centre inside 200 km union buffer; not an ocean mask"}
    result["heat_1_50m"] = layer_heat(sample.to, 1, 50).where(inside)
    result["heat_50_150m"] = layer_heat(sample.to, 50, 150).where(inside)
    for name in ["heat_1_50m", "heat_50_150m"]:
        delta = result[name] - result[name].isel(time=0, drop=True)
        delta.attrs = dict(result[name].attrs)
        delta.attrs["long_name"] = f"Change in {name} relative to 2020-09-13T12:00Z"
        result[f"delta_{name}"] = delta
    # A fixed spatial support across depths and dates prevents mask-driven
    # changes in the example's regional means and vertical profiles.
    common = inside & sample.to.notnull().all(("time", "depth"))
    if not bool(common.any()):
        raise ValueError("No complete water columns in the sample buffer.")
    result["common_column_mask"] = common.astype("int8")
    result.common_column_mask.attrs = {"long_name": "Inside buffer and valid at all 20 levels and three dates"}
    result.attrs = {"source_collection": COLLECTION, "reference_date": DATES[0],
                    "method_note": "Approximate heat content; rho=1025 kg/m3, cp=3990 J/(kg K), reference=0 degC; no 0-1m extrapolation"}
    encoding = {name: {"zlib": True, "complevel": 4} for name in result.data_vars}
    result.to_netcdf(ROOT / "data" / "ianos_heat_examples.nc", engine="h5netcdf", encoding=encoding)
    return result


def basemap(ax, geometry, track):
    ax.set_extent([11.8, 25.8, 30.1, 41.3], crs=CRS)
    ax.set_facecolor("#edf3f7")
    ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor="#deded5", edgecolor="none", zorder=3)
    ax.coastlines(resolution="50m", color="#626a67", linewidth=0.55, zorder=4)
    ax.add_geometries([geometry], CRS, facecolor="none", edgecolor="#2d3d44", linewidth=0.9, zorder=5)
    line, = ax.plot(track[0], track[1], transform=CRS, color="#b81936", linewidth=0.8, zorder=6)
    line.set_path_effects([path_effects.Stroke(linewidth=1.5, foreground="white", alpha=0.75), path_effects.Normal()])
    grid = ax.gridlines(draw_labels=True, linewidth=0.35, alpha=0.3,
                        xlocs=[12, 16, 20, 24], ylocs=[32, 36, 40])
    grid.top_labels = grid.right_labels = False
    grid.xlabel_style = grid.ylabel_style = {"size": 8}


def plot_temperature(sample, derived, geometry, track):
    chosen = [1, 46, 104]
    fig, axes = plt.subplots(3, 3, figsize=(15, 14), subplot_kw={"projection": CRS}, layout="constrained")
    for row, depth in enumerate(chosen):
        for column, date in enumerate(DATES):
            ax = axes[row, column]
            data = sample.to.isel(time=column).sel(depth=depth).where(derived.inside_buffer == 1)
            image = ax.pcolormesh(sample.longitude, sample.latitude, data,
                                  cmap="turbo", vmin=13, vmax=30, shading="auto", transform=CRS)
            basemap(ax, geometry, track)
            label = "quasi-superficie" if depth == 1 else "profondità"
            ax.set_title(f"{date} · {depth} m ({label})", fontsize=10)
    fig.colorbar(image, ax=axes, orientation="horizontal", shrink=0.7, pad=0.025,
                 label="Temperatura dell'acqua (°C) · scala comune a tutti i pannelli")
    fig.suptitle("4DMED-SEA | temperatura prima, durante e dopo Ianos\n13, 16 e 19 settembre 2020, ore 12 UTC · griglia ~1/24°", fontsize=16)
    fig.savefig(ROOT / "temperature_maps.png", dpi=160)
    plt.close(fig)


def plot_heat(sample, derived, geometry, track):
    fig, axes = plt.subplots(2, 2, figsize=(13, 11), subplot_kw={"projection": CRS}, layout="constrained")
    for column, (name, label) in enumerate([("heat_1_50m", "1–50 m"), ("heat_50_150m", "50–150 m")]):
        for row in range(2):
            ax = axes[row, column]
            if row == 0:
                data = derived[name].isel(time=1)
                limits = {"vmin": 0, "vmax": 8000, "cmap": "YlOrRd"}
                title = f"16 settembre · strato {label}"
                color_label = "Contenuto stimato rispetto a 0 °C (MJ/m²)"
            else:
                data = derived[f"delta_{name}"].isel(time=2)
                limits = {"vmin": -400, "vmax": 400, "cmap": "RdBu_r"}
                title = f"Variazione 19 − 13 settembre · {label}"
                color_label = "Variazione stimata (MJ/m²)"
            image = ax.pcolormesh(sample.longitude, sample.latitude, data, shading="auto", transform=CRS, **limits)
            basemap(ax, geometry, track)
            ax.set_title(title, fontsize=11)
            fig.colorbar(image, ax=ax, orientation="horizontal", shrink=0.85, pad=0.03,
                         label=color_label, extend="both" if row else "neither")
    fig.suptitle("4DMED-SEA | contenuto di calore per strato: stima derivata\nρ = 1025 kg/m³; cₚ = 3990 J/(kg K) · non è un flusso di calore", fontsize=15)
    fig.savefig(ROOT / "heat_content.png", dpi=160)
    plt.close(fig)


def summary_and_profiles(sample, derived):
    common = derived.common_column_mask == 1
    weights = np.cos(np.deg2rad(sample.latitude))
    mean = sample.to.where(common).weighted(weights).mean(("latitude", "longitude"))
    fig, axes = plt.subplots(1, 2, figsize=(12, 7), layout="constrained", sharey=True)
    colours = ["#2676aa", "#e38920", "#9e2342"]
    rows = []
    for i, (date, colour) in enumerate(zip(DATES, colours)):
        profile = mean.isel(time=i)
        axes[0].plot(profile, profile.depth, color=colour, label=date, marker=".")
        if i:
            axes[1].plot(profile - mean.isel(time=0), profile.depth, color=colour, label=f"{date} − {DATES[0]}", marker=".")
        row = {"date_utc": date + "T12:00:00Z", "common_water_columns": int(common.sum())}
        for depth in [1, 46, 104]:
            row[f"mean_temperature_{depth}m_degC"] = float(profile.sel(depth=depth))
        for name in ["heat_1_50m", "heat_50_150m", "delta_heat_1_50m", "delta_heat_50_150m"]:
            row[f"mean_{name}_MJ_m2"] = float(derived[name].isel(time=i).where(common).weighted(weights).mean())
        rows.append(row)
    axes[0].invert_yaxis()
    axes[0].set_ylabel("Profondità (m, positiva verso il basso)")
    axes[0].set_xlabel("Temperatura media (°C)")
    axes[0].set_title("Profilo medio nella fascia")
    axes[1].axvline(0, color="#768590", linewidth=0.8)
    axes[1].set_xlabel("Differenza di temperatura (°C)")
    axes[1].set_title("Differenza rispetto al 13 settembre")
    for ax in axes:
        ax.grid(alpha=0.2)
        ax.legend(fontsize=9)
    fig.suptitle(f"Ianos | {int(common.sum()):,} colonne d'acqua complete, comuni a tutte le date\nMedia pesata per cos(latitudine), entro la fascia di 200 km", fontsize=14)
    fig.savefig(ROOT / "temperature_profiles.png", dpi=160)
    plt.close(fig)
    with (ROOT / "regional_summary.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    return rows


def validate(sample, derived):
    if list(np.datetime_as_string(sample.time.values, unit="D")) != DATES:
        raise AssertionError("Unexpected sample dates")
    if sample.sizes["depth"] != 20 or not np.all(np.diff(sample.depth) > 0):
        raise AssertionError("Unexpected depth coordinates")
    minimum, maximum = float(sample.to.min()), float(sample.to.max())
    if not 0 < minimum < maximum < 40:
        raise AssertionError(f"Unexpected temperature range: {minimum}, {maximum}")
    # An analytic constant-temperature column checks units, integration bounds,
    # and interpolation; an incomplete column must never produce a heat value.
    constant = xr.DataArray(np.full(20, 20.0), dims="depth", coords={"depth": sample.depth})
    np.testing.assert_allclose(float(layer_heat(constant, 1, 50)), RHO * CP * 20 * 49 / 1e6)
    constant[5] = np.nan
    assert np.isnan(layer_heat(constant, 1, 50))
    total = layer_heat(sample.to, 1, 150).where(derived.inside_buffer == 1)
    np.testing.assert_allclose(derived.heat_1_50m + derived.heat_50_150m, total, rtol=1e-6, equal_nan=True)
    assert float(abs(derived.delta_heat_1_50m.isel(time=0)).max()) == 0
    # Validate only this example's files; the same cache also holds longer movies.
    for path in [ROOT/"data/ianos_temperature_3days.nc", ROOT/"data/ianos_heat_examples.nc"]:
        with xr.open_dataset(path, engine="h5netcdf") as saved:
            assert saved.sizes["time"] == 3
    return {"temperature_min_degC": minimum, "temperature_max_degC": maximum,
            "checks": ["exact dates", "20 ordered depths", "temperature range", "constant profile integral", "missing profile remains NaN", "layer additivity", "zero baseline change", "NetCDF reopen"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Require existing local NetCDF; no dataset download")
    args = parser.parse_args()
    geometry = load_geometry()
    sample = download_sample(geometry, args.offline)
    derived = derive(sample, geometry)
    with (ROOT.parent / "ianos.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = sorted(csv.DictReader(handle), key=lambda row: row["datetime_utc"])
    track = ([float(row["longitude"]) for row in rows], [float(row["latitude"]) for row in rows])
    checks = validate(sample, derived)
    plot_temperature(sample, derived, geometry, track)
    plot_heat(sample, derived, geometry, track)
    summary = summary_and_profiles(sample, derived)
    manifest = {
        "created_utc": datetime.now(timezone.utc).isoformat(),
        "source_url": sample.attrs["source_url"], "collection": COLLECTION,
        "dimensions": dict(sample.sizes), "dates": DATES,
        "depths_m": sample.depth.values.tolist(),
        "actual_grid_spacing_degrees": {axis: float(sample[axis].diff(axis).median()) for axis in ["latitude", "longitude"]},
        "bounding_box": [float(sample.longitude.min()), float(sample.latitude.min()), float(sample.longitude.max()), float(sample.latitude.max())],
        "validation": checks, "regional_summary": summary,
        "files": {path.name: {"bytes": path.stat().st_size, "sha256": hashlib.sha256(path.read_bytes()).hexdigest()} for path in (ROOT / "data").glob("*.nc")},
    }
    save_json(ROOT / "download_manifest.json", manifest)
    print(json.dumps(manifest, indent=2), flush=True)


if __name__ == "__main__":
    main()
