"""Animate every Ianos track observation against un-interpolated daily 4DMED fields."""

import argparse
import csv
import json
import shutil
import subprocess
from datetime import datetime, timezone

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as effects
from matplotlib.lines import Line2D
import numpy as np
from PIL import Image
import shapely
import xarray as xr

from download_and_plot import ROOT, CATALOG, COLLECTION, get_json, save_json, load_geometry, layer_heat


CRS = ccrs.PlateCarree()
FPS = 24
DURATION_SECONDS = 12
HOLD_FRAMES = 6
TEMPERATURE_LIMITS = (13, 30)
HEAT_CHANGE_LIMITS = (-400, 400)
DELTA_DEPTHS = [1, 3, 5, 7, 10, 13]
DEPTH_STRIDE = 1


def delta_temperature(ds, mode):
    """Pointwise daily differences at six exact native depths."""
    temperature = ds.to.sel(depth=DELTA_DEPTHS)
    if mode == "initial":
        reference = temperature.isel(time=0, drop=True)
    elif mode == "daily":
        # The first displayed day also needs a real preceding field, not zeros.
        extra_path = ROOT / "data" / "ianos_temperature_3days.nc"
        with xr.open_dataset(extra_path, engine="h5netcdf") as extra:
            previous_day = extra.to.sel(time=ds.time.values[0] - np.timedelta64(1, "D"), depth=DELTA_DEPTHS).load()
        extended = xr.concat([previous_day.expand_dims(time=[previous_day.time.values]), temperature], dim="time")
        reference = extended.sel(time=ds.time.values-np.timedelta64(1, "D"))
        # Compare the same physical cell and depth; avoid timestamp alignment.
        reference = reference.assign_coords(time=ds.time)
    else:
        raise ValueError(f"Unknown delta mode: {mode}")
    result = temperature - reference
    result.attrs = {"units": "degrees_C", "formula": "T(t)-T(t-24h)" if mode == "daily" else "T(t)-T(initial)"}
    # Validate direct numeric differences, including missing-value propagation.
    np.testing.assert_array_equal(result.values, temperature.values-reference.values)
    if mode == "initial":
        valid = np.isfinite(temperature.isel(time=0))
        assert np.all(result.isel(time=0).values[valid.values] == 0)
    return result


def common_delta_limits(ds, geometry):
    x, y = np.meshgrid(ds.longitude, ds.latitude)
    inside = shapely.contains_xy(geometry, x, y)
    extremes = []
    for mode in ["daily", "initial"]:
        values = delta_temperature(ds, mode).values
        extremes.append(float(np.nanmax(np.abs(values[:, :, inside]))))
    bound = max(.5, np.ceil(max(extremes)*2)/2)
    return (-float(bound), float(bound))


def read_observations():
    with (ROOT.parent / "ianos.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = sorted(csv.DictReader(handle), key=lambda row: row["datetime_utc"])
    times = np.array([row["datetime_utc"].removesuffix("Z") for row in rows], dtype="datetime64[ns]")
    lons = np.array([float(row["longitude"]) for row in rows])
    lats = np.array([float(row["latitude"]) for row in rows])
    if not np.all(np.diff(times) > np.timedelta64(0, "s")):
        raise ValueError("Track timestamps must be strictly increasing.")
    return times, lons, lats


def daily_sample(times, offline):
    path = ROOT / "data" / "ianos_temperature_daily_track.nc"
    requested = np.arange(times[0].astype("datetime64[D]"), times[-1].astype("datetime64[D]") + np.timedelta64(1, "D"),
                          dtype="datetime64[D]").astype("datetime64[ns]") + np.timedelta64(12, "h")
    if path.exists():
        ds = xr.load_dataset(path, engine="h5netcdf")
        np.testing.assert_array_equal(ds.time.values, requested)
        return ds
    if offline:
        raise FileNotFoundError(f"Missing daily sample: {path}")
    item = get_json(f"{CATALOG}/collections/{COLLECTION}/items?limit=1")["features"][0]
    url = item["assets"]["data"]["href"]
    source = xr.open_zarr(url, consolidated=True)
    west, south, east, north = load_geometry().bounds
    subset = source[["to"]].sel(time=requested,
                                longitude=slice(west - 0.25, east + 0.25),
                                latitude=slice(south - 0.25, north + 0.25))
    print(f"Downloading five daily fields, {dict(subset.sizes)}", flush=True)
    subset.load(scheduler="single-threaded")
    subset.attrs.update({
        "source_collection": COLLECTION, "source_url": url, "source_catalog": CATALOG,
        "source_license": "CC-BY-4.0", "downloaded_utc": datetime.now(timezone.utc).isoformat(),
        "subset_description": "All five daily temperature fields spanning the Ianos track, 14-18 September 2020, 12 UTC",
        "metadata_note": "Original ARMOR3D/GLO and step=0.25 attributes are retained; actual grid is ~1/24 degree; see README.md.",
    })
    for variable in subset.variables.values():
        variable.encoding = {}
    path.parent.mkdir(parents=True, exist_ok=True)
    subset.to_netcdf(path, engine="h5netcdf", encoding={
        "to": {"dtype": "float32", "zlib": True, "complevel": 4, "_FillValue": np.nan},
    })
    source.close()
    print(f"Daily sample saved: {path.stat().st_size / 1e6:.2f} MB", flush=True)
    return xr.load_dataset(path, engine="h5netcdf")


def fields_for_video(ds, geometry, first_four_depths=False, delta_mode=None):
    if delta_mode:
        delta = delta_temperature(ds, delta_mode)
        fields = [delta.sel(depth=depth) for depth in DELTA_DEPTHS]
    elif first_four_depths:
        # Exact source levels only: no depth interpolation, mean or integral.
        depths = ds.depth.values[:4]
        np.testing.assert_array_equal(depths, [1, 3, 5, 7])
        fields = [ds.to.sel(depth=depth) for depth in depths]
    else:
        upper = layer_heat(ds.to, 1, 50)
        deep = layer_heat(ds.to, 50, 150)
        fields = [ds.to.sel(depth=1), ds.to.sel(depth=104),
                  upper - upper.isel(time=0), deep - deep.isel(time=0)]
    x, y = np.meshgrid(ds.longitude, ds.latitude)
    inside = xr.DataArray(
        shapely.contains_xy(geometry, x, y),
        coords={"latitude": ds.latitude, "longitude": ds.longitude},
        dims=("latitude", "longitude"),
    )
    fields = [field.where(inside) for field in fields]
    assert all(field.sizes["time"] == 5 for field in fields)
    if delta_mode:
        for field in fields:
            assert field.sizes["time"] == ds.sizes["time"]
    elif first_four_depths:
        for field in fields:
            np.testing.assert_array_equal(field.values, ds.to.sel(depth=float(field.depth)).where(inside).values)
    else:
        assert float(abs(fields[2].isel(time=0)).max()) == 0
        assert float(abs(fields[3].isel(time=0)).max()) == 0
    return fields


def video_figure(ds, fields, lons, lats, geometry, first_four_depths=False, delta_mode=None, delta_limits=None, minimal_english=False):
    fig, grid = plt.subplots(2, 3 if delta_mode else 2, figsize=(16, 9), dpi=120,
                             subplot_kw={"projection": CRS})
    fig.subplots_adjust(left=0.035, right=0.975, top=0.855, bottom=0.13,
                        hspace=0.32, wspace=0.10)
    if minimal_english:
        fig.subplots_adjust(left=0.035, right=0.975, top=0.89, bottom=0.045,
                            hspace=0.32, wspace=0.10)
    fig.patch.set_facecolor("#f6f8fa")
    titles = ["Temperatura a 1 m · prossima alla superficie", "Temperatura a 104 m",
              "Variazione del calore stimato · strato 1–50 m",
              "Variazione del calore stimato · strato 50–150 m"]
    norms = [(*TEMPERATURE_LIMITS, "turbo")] * 2 + [(*HEAT_CHANGE_LIMITS, "RdBu_r")] * 2
    if first_four_depths:
        titles = [f"Temperatura a {float(field.depth):g} m · livello originale" for field in fields]
        norms = [(*TEMPERATURE_LIMITS, "turbo")] * 4
    if delta_mode:
        titles = [f"ΔT a {float(field.depth):g} m · livello originale" for field in fields]
        norms = [(*delta_limits, "RdBu_r")] * 6
    if minimal_english:
        titles = [f"{float(field.depth):g} m" for field in fields]
    meshes, moving = [], []
    for i, ax in enumerate(grid.flat):
        ax.set_extent([11.8, 25.8, 30.1, 41.3], crs=CRS)
        ax.set_facecolor("#e8f0f5")
        mesh = ax.pcolormesh(ds.longitude, ds.latitude, fields[i].isel(time=0),
                             transform=CRS, shading="auto", vmin=norms[i][0], vmax=norms[i][1], cmap=norms[i][2])
        meshes.append(mesh)
        ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor="#deded5", edgecolor="none", zorder=3)
        ax.coastlines("50m", linewidth=0.5, color="#626a67", zorder=4)
        ax.add_geometries([geometry], CRS, facecolor="none", edgecolor="#2d3d44",
                          linewidth=0.9, zorder=5)
        ax.plot(lons, lats, color="#454e57", linewidth=0.65, linestyle="--", transform=CRS, alpha=0.6, zorder=5)
        ax.set_title(titles[i], fontsize=10, pad=5)
        labels = ax.gridlines(draw_labels=True, linewidth=0.3, alpha=0.25,
                              xlocs=[12, 16, 20, 24, 28], ylocs=[32, 36, 40])
        labels.top_labels = labels.right_labels = False
        labels.xlabel_style = labels.ylabel_style = {"size": 7}
        colour_label = "Temperatura (°C)" if first_four_depths or i < 2 else "ΔH dal 14 settembre, 12 UTC (MJ/m²)"
        if delta_mode:
            colour_label = "ΔT (°C) · blu: raffreddamento, rosso: riscaldamento"
        if minimal_english:
            colour_label = "°C"
        bar = fig.colorbar(mesh, ax=ax, orientation="horizontal", fraction=0.045, pad=0.055,
                           shrink=0.8, extend="both")
        bar.set_label(colour_label, fontsize=8)
        bar.ax.tick_params(labelsize=7)
        trail, = ax.plot([], [], color="#bd1735", linewidth=1.35, transform=CRS, animated=True)
        trail.set_path_effects([effects.Stroke(linewidth=2.2, foreground="white"), effects.Normal()])
        center, = ax.plot([], [], marker="o", markersize=6.5, markeredgecolor="white",
                           markeredgewidth=1.3, color="#bd1735", transform=CRS, animated=True)
        moving.append((ax, trail, center))
    heading = "Ianos | temperatura ai primi quattro livelli: 1, 3, 5 e 7 m" if first_four_depths else "Ianos | evoluzione lungo l'intera traccia"
    if delta_mode:
        reference_label = "giorno precedente" if delta_mode == "daily" else str(ds.time.values[0].astype("datetime64[m]")).replace("T", " ") + " UTC"
        heading = f"Ianos | ΔT rispetto al {reference_label} · sei livelli separati"
    if minimal_english:
        heading = ("Ianos | ΔT from previous day" if delta_mode == "daily" else
                   "Ianos | ΔT from " + str(ds.time.values[0].astype("datetime64[m]")).replace("T", " ") + " UTC")
    fig.text(0.055, 0.966, heading, fontsize=18 if delta_mode else 20,
             weight="bold", color="#1c343f", va="top")
    track_label = fig.text(0.055, 0.914, "", fontsize=11, color="#1c343f", animated=True)
    ocean_label = fig.text(0.52, 0.914, "", fontsize=11, color="#1c343f", animated=True)
    if not minimal_english:
        fig.legend(handles=[
        Line2D([], [], color="#bd1735", marker="o", markersize=4, label="Centro e traccia percorsa"),
        Line2D([], [], color="#2d3d44", label="Fascia complessiva di 200 km"),
        Line2D([], [], color="#454e57", linestyle="--", label="Traccia completa di riferimento"),
        ], loc="lower center", bbox_to_anchor=(0.5, 0.056), ncol=3, frameon=False, fontsize=9)
        fig.text(0.055, 0.044, "Traccia: un punto ogni 5 min. Oceano: un campo ogni 24 h, mantenuto fino al successivo; nessuna interpolazione temporale.", fontsize=9, color="#526774")
    footer = ("4DMED-SEA · griglia originale ~1/24° · livelli separati, nessuna media verticale o spaziale · timestamp oceanico nominale · coste Natural Earth"
              if first_four_depths else "4DMED-SEA · griglia ~1/24° · ΔH stimato con ρ=1025 kg/m³ e cₚ=3990 J/(kg K) · coste Natural Earth")
    if delta_mode:
        footer = "4DMED-SEA · differenze nella stessa cella e profondità · nessuna media verticale o spaziale · timestamp nominali · coste Natural Earth"
    if not minimal_english:
        fig.text(0.055, 0.023, footer, fontsize=8, color="#647581")
    return fig, meshes, moving, track_label, ocean_label


def render(ds, times, lons, lats, ffmpeg, first_four_depths=False, delta_mode=None, delta_limits=None, minimal_english=False):
    geometry = load_geometry()
    fields = fields_for_video(ds, geometry, first_four_depths, delta_mode)
    ocean_indices = np.searchsorted(ds.time.values, times, side="right") - 1
    if (ocean_indices < 0).any():
        raise ValueError("No ocean field precedes the first track timestamp.")
    if not np.all((times - ds.time.values[ocean_indices]) < np.timedelta64(24, "h")):
        raise ValueError("A daily ocean field is missing.")
    # Sample actual observed positions for a 12-second, 24-fps video. The
    # progressive trail still draws every original observation up to that time.
    count = FPS * DURATION_SECONDS - 2 * HOLD_FRAMES
    sampled = np.rint(np.linspace(0, len(times) - 1, count)).astype(int)
    # Retain the exact midpoint observation for the existing preview artifact.
    sampled[np.argmin(abs(sampled - len(times) // 2))] = len(times) // 2
    indices = [0] * HOLD_FRAMES + sampled.tolist() + [len(times) - 1] * HOLD_FRAMES
    fig, meshes, moving, track_label, ocean_label = video_figure(ds, fields, lons, lats, geometry, first_four_depths, delta_mode, delta_limits, minimal_english)
    width, height = fig.canvas.get_width_height()
    suffix = "_first_four_depths" if first_four_depths else ""
    if delta_mode:
        suffix = f"_delta_{delta_mode}_six_depths"
        if DEPTH_STRIDE != 1:
            suffix += f"_stride{DEPTH_STRIDE}"
        if minimal_english:
            suffix += "_en"
    path = ROOT / f"ianos_4dmed_evolution{suffix}.mp4"
    command = [ffmpeg, "-y", "-loglevel", "warning", "-f", "rawvideo", "-vcodec", "rawvideo",
               "-pix_fmt", "rgba", "-s", f"{width}x{height}", "-r", str(FPS), "-i", "-",
               "-an", "-c:v", "libx264", "-preset", "fast", "-crf", "20", "-pix_fmt", "yuv420p",
               "-movflags", "+faststart", str(path)]
    # Save real rendered frames for inspection, not a separately drawn preview.
    preview_indices = {0, len(times) // 2, len(times) - 1}
    previews_saved, manifest_rows = set(), []
    previous_ocean = None
    log_path = ROOT / (f"data/video_render{suffix}.log" if suffix else "video_render.log")
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=log)
        try:
            for frame, index in enumerate(indices):
                ocean_index = int(ocean_indices[index])
                if ocean_index != previous_ocean:
                    for mesh, field in zip(meshes, fields):
                        mesh.set_array(field.isel(time=ocean_index).values)
                    fig.canvas.draw()
                    background = fig.canvas.copy_from_bbox(fig.bbox)
                    previous_ocean = ocean_index
                    print(f"Ocean field: {str(ds.time.values[ocean_index])[:16]} UTC", flush=True)
                fig.canvas.restore_region(background)
                for ax, trail, center in moving:
                    trail.set_data(lons[:index + 1], lats[:index + 1])
                    center.set_data([lons[index]], [lats[index]])
                    for artist in [trail, center]:
                        ax.draw_artist(artist)
                track_time = str(times[index].astype("datetime64[m]")).replace("T", " ")
                ocean_time = str(ds.time.values[ocean_index].astype("datetime64[m]")).replace("T", " ")
                track_label.set_text(f"Traccia: {track_time} UTC  ·  punto {index + 1}/{len(times)}")
                ocean_heading = "Campo nominale" if first_four_depths or delta_mode else "Campo oceanico"
                ocean_label.set_text(f"{ocean_heading}: {ocean_time} UTC  ·  {ocean_index + 1}/{len(ds.time)}")
                if minimal_english:
                    track_label.set_text("")
                    ocean_label.set_text("")
                fig.draw_artist(track_label)
                fig.draw_artist(ocean_label)
                rgba = np.asarray(fig.canvas.buffer_rgba())
                process.stdin.write(rgba.tobytes())
                if index in preview_indices and index not in previews_saved:
                    Image.fromarray(rgba).convert("RGB").save(ROOT / f"video_frame{suffix}_{index:04d}.png")
                    previews_saved.add(index)
                manifest_rows.append({"frame": frame, "video_seconds": frame / FPS,
                                      "track_point": index, "track_time_utc": track_time,
                                      "ocean_time_utc": ocean_time,
                                      "longitude": float(lons[index]), "latitude": float(lats[index])})
                if delta_mode:
                    reference = ds.time.values[ocean_index]-np.timedelta64(1,"D") if delta_mode == "daily" else ds.time.values[0]
                    manifest_rows[-1]["reference_time_utc"] = str(reference.astype("datetime64[m]"))
                if frame % 200 == 0:
                    print(f"Encoded {frame + 1}/{len(indices)} frames", flush=True)
        finally:
            process.stdin.close()
            code = process.wait()
            plt.close(fig)
        if code:
            raise RuntimeError(f"ffmpeg exited {code}; see {log_path}")
    with (ROOT / f"video_frames{suffix}.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=manifest_rows[0].keys())
        writer.writeheader()
        writer.writerows(manifest_rows)
    metadata = {
        "video_file": path.name, "video_bytes": path.stat().st_size,
        "fps": FPS, "frames": len(indices), "duration_seconds": len(indices) / FPS,
        "width": width, "height": height, "track_points": len(times),
        "rendered_track_positions": len(set(indices)),
        "frame_sampling": "Actual track observations sampled for 12 seconds at 24 fps; the progressive trail retains every source point.",
        "colorbar_limits": {"temperature_degC": list(TEMPERATURE_LIMITS),
                            "heat_change_MJ_m2": list(HEAT_CHANGE_LIMITS)},
        "track_start_utc": str(times[0]), "track_end_utc": str(times[-1]),
        "track_step_seconds": np.unique(np.diff(times).astype("timedelta64[s]").astype(int)).tolist(),
        "ocean_timestamps_utc": [str(value) for value in ds.time.values],
        "temporal_policy": "Last daily field whose timestamp is <= track timestamp; held constant until next field. No interpolation or temporal averaging.",
        "spatial_policy": "All four fields masked to grid centres inside the fixed union of 200 km buffers along the full track. Fixed boundary outline, no moving circle.",
        "heat_reference_utc": str(ds.time.values[0]),
        "heat_method": "Same approximate layer integrals as README.md; rho=1025, cp=3990. Differences from 14 September 12 UTC.",
        "source_url": ds.attrs["source_url"], "hold_frames_at_each_end": HOLD_FRAMES,
    }
    if first_four_depths:
        metadata["colorbar_limits"] = {"temperature_degC": list(TEMPERATURE_LIMITS)}
        metadata["depths_m"] = [float(field.depth) for field in fields]
        metadata["variable"] = "to"
        metadata["vertical_policy"] = "Exact native levels 1, 3, 5, 7 m shown separately. No vertical interpolation, averaging or integration."
        metadata["spatial_policy"] = "Native grid values masked to fixed union of 200 km buffers along full track. No spatial aggregation. No moving circle."
        metadata["timestamp_note"] = "Nominal daily field timestamps; acquisition time and temporal representativeness not established. Holding fields until next nominal timestamp is a display convention."
        metadata.pop("heat_reference_utc")
        metadata.pop("heat_method")
    if delta_mode:
        metadata["colorbar_limits"] = {"delta_temperature_degC": list(delta_limits)}
        metadata["depths_m"] = DELTA_DEPTHS
        metadata["variable"] = "delta_temperature"
        metadata["delta_formula"] = "T(t)-T(t-24h)" if delta_mode == "daily" else "T(t)-T(initial)"
        metadata["reference_times_utc"] = [str(t-np.timedelta64(1,"D") if delta_mode == "daily" else ds.time.values[0]) for t in ds.time.values]
        metadata["vertical_policy"] = "Exact native levels selected by index stride; no vertical averaging, integration or interpolation"
        metadata["depth_index_stride"] = DEPTH_STRIDE
        metadata["presentation"] = ("English main title, depth and colorbar units only; no subtitles, date annotations, descriptions or legend"
                                    if minimal_english else "Annotated Italian layout")
        metadata["spatial_policy"] = "Pointwise differences on original grid at identical cell and depth, masked to fixed union of 200 km buffers; no spatial aggregation or moving circle"
        metadata["timestamp_note"] = "Nominal daily timestamps; field holding is a display convention, not a verified acquisition time"
        metadata["initial_reference_policy"] = "Latest nominal field not after track start (14 September 2020 12 UTC). Daily-difference mode additionally uses 13 September 12 UTC for its first field."
        metadata["color_scale_policy"] = "Same symmetric scale in both videos, rounded outward to nearest 0.5 degC to cover all finite values at all six depths inside ROI"
        metadata["finite_field_ranges_degC"] = [[float(field.min()), float(field.max())] for field in fields]
        metadata.pop("heat_reference_utc", None)
        metadata.pop("heat_method", None)
    save_json(ROOT / f"video_manifest{suffix}.json", metadata)
    print(json.dumps(metadata, indent=2), flush=True)


def main():
    global DELTA_DEPTHS, DEPTH_STRIDE
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline", action="store_true", help="Require existing daily NetCDF; coastlines must also be cached.")
    parser.add_argument("--download-only", action="store_true")
    parser.add_argument("--first-four-depths", action="store_true", help="Four temperature panels at native 1, 3, 5, 7 m; separate video, no layer integrals")
    parser.add_argument("--delta-mode", choices=["daily", "initial", "both"], help="Six native levels; difference from preceding day or fixed initial field, or create both videos")
    parser.add_argument("--depth-stride", type=int, default=1, help="Index stride for six native depths in delta videos")
    parser.add_argument("--minimal-english", action="store_true", help="English main title; keep depth and colorbar units, remove other text")
    args = parser.parse_args()
    if args.first_four_depths and args.delta_mode:
        parser.error("Choose either --first-four-depths or --delta-mode")
    if args.depth_stride < 1:
        parser.error("--depth-stride must be positive")
    if (args.depth_stride != 1 or args.minimal_english) and not args.delta_mode:
        parser.error("--depth-stride and --minimal-english require --delta-mode")
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg and not args.download_only:
        parser.error("ffmpeg is required on PATH to create the MP4")
    times, lons, lats = read_observations()
    ds = daily_sample(times, args.offline)
    if args.delta_mode:
        DEPTH_STRIDE = args.depth_stride
        DELTA_DEPTHS = ds.depth.values[::DEPTH_STRIDE][:6].astype(float).tolist()
        if len(DELTA_DEPTHS) != 6:
            parser.error("Stride does not leave six available native depths")
    if not args.download_only:
        if args.delta_mode:
            limits = common_delta_limits(ds, load_geometry())
            modes = ["daily", "initial"] if args.delta_mode == "both" else [args.delta_mode]
            for mode in modes:
                render(ds, times, lons, lats, ffmpeg, delta_mode=mode, delta_limits=limits, minimal_english=args.minimal_english)
        else:
            render(ds, times, lons, lats, ffmpeg, args.first_four_depths)


if __name__ == "__main__":
    main()
