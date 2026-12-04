"""One-day 4DMED-only interpolation experiment, using existing local data.

Run with --day 2020-09-17 (default), from 12 UTC to the next day at 12 UTC.
Requires those two consecutive daily fields. Outputs a figure and provenance JSON.
No downloads, temporal extrapolation, or spatial averaging.
"""

import argparse
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shapely
import xarray as xr
from pyproj import Geod

from download_and_plot import ROOT, CRS, basemap, load_geometry


def interpolate_with_provenance(native, targets):
    """Linear blend of adjacent valid fields; preserve exact native timestamps."""
    source_times = native.time.values
    if not np.all(np.diff(source_times) == np.timedelta64(24, "h")):
        raise ValueError("This experiment expects consecutive daily fields")
    fields, provenance = [], []
    for target in targets:
        if target < source_times[0] or target > source_times[-1]:
            raise ValueError(f"No bracketing daily fields for {target}; extrapolation is forbidden")
        exact = np.flatnonzero(source_times == target)
        if exact.size:
            indices, weights = [int(exact[0])], [1.0]
            value = native.isel(time=indices[0], drop=True)
            kind = "native_daily_field"
        else:
            right = int(np.searchsorted(source_times, target))
            indices = [right - 1, right]
            fraction = float((target - source_times[right - 1]) / (source_times[right] - source_times[right - 1]))
            weights = [1 - fraction, fraction]
            # NaN propagates if either source is missing: do not fill ocean/land gaps.
            value = sum(weight * native.isel(time=i, drop=True) for i, weight in zip(indices, weights))
            kind = "linear_temporal_interpolation"
        fields.append(value.expand_dims(time=[target]))
        provenance.append({"time_utc": str(target), "kind": kind,
                           "sources_utc": [str(source_times[i]) for i in indices], "weights": weights})
    return xr.concat(fields, dim="time"), provenance


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--day", default="2020-09-17")
    args = parser.parse_args()
    start = np.datetime64(args.day, "D").astype("datetime64[ns]") + np.timedelta64(12, "h")
    targets = start + np.arange(0, 25, 6) * np.timedelta64(1, "h")
    needed = start + np.array([0, 24]) * np.timedelta64(1, "h")
    filename = ROOT / "data" / "ianos_temperature_daily_track.nc"
    with xr.open_dataset(filename, engine="h5netcdf") as ds:
        native = ds.to.sel(time=needed).load()
    fields, provenance = interpolate_with_provenance(native, targets)

    # Checks specifically address interpolation mistakes and changed validity masks.
    for output, source in [(0, 0), (4, 1)]:
        np.testing.assert_array_equal(fields.isel(time=output).values, native.isel(time=source).values)
    for output, weights in [(1, (.75, .25)), (2, (.5, .5)), (3, (.25, .75))]:
        expected = weights[0] * native.isel(time=0).values + weights[1] * native.isel(time=1).values
        np.testing.assert_allclose(fields.isel(time=output).values, expected, equal_nan=True)
    expected_valid = np.isfinite(native.isel(time=0)) & np.isfinite(native.isel(time=1))
    np.testing.assert_array_equal(np.isfinite(fields.isel(time=2)), expected_valid)

    geometry = load_geometry()
    lon, lat = np.meshgrid(native.longitude, native.latitude)
    inside = shapely.contains_xy(geometry, lon, lat)
    surface_valid = inside & np.isfinite(native.sel(depth=1)).all("time").values
    column_valid = inside & np.isfinite(native.values).all(axis=(0, 1))
    if not column_valid.any():
        raise ValueError("No complete fixed column in buffer")
    track = pd.read_csv(ROOT.parent / "ianos.csv", parse_dates=["datetime_utc"])
    centre = track.set_index("datetime_utc").loc[pd.Timestamp(targets[2]).tz_localize("UTC")]
    geod = Geod(ellps="WGS84")
    distance = geod.inv(np.full(column_valid.sum(), centre.longitude), np.full(column_valid.sum(), centre.latitude), lon[column_valid], lat[column_valid])[2]
    chosen = int(np.argmin(distance))
    probe_lon, probe_lat = lon[column_valid][chosen], lat[column_valid][chosen]
    profiles = fields.sel(longitude=probe_lon, latitude=probe_lat)
    surface = fields.sel(depth=1).where(surface_valid)
    delta_surface = surface.isel(time=-1) - surface.isel(time=0)
    utc_start, utc_end = [pd.Timestamp(t).tz_localize("UTC") for t in (targets[0], targets[-1])]
    day_track = track[(track.datetime_utc >= utc_start) & (track.datetime_utc <= utc_end)]

    fig = plt.figure(figsize=(18, 11), layout="constrained")
    grid = fig.add_gridspec(2, 3)

    def map_context(ax):
        basemap(ax, geometry, (day_track.longitude, day_track.latitude))
        ax.plot(track.longitude, track.latitude, color="#636363", ls="--", lw=.6, transform=CRS, zorder=5)
        ax.plot(probe_lon, probe_lat, "ko", ms=5, transform=CRS, zorder=8)
        ax.text(probe_lon+.15, probe_lat+.15, "P", transform=CRS, zorder=9, weight="bold")

    for col, ti in enumerate([0, 2, 4]):
        ax = fig.add_subplot(grid[0, col], projection=CRS)
        im = ax.pcolormesh(lon, lat, surface.isel(time=ti), shading="auto", cmap="turbo", vmin=13, vmax=30, transform=CRS)
        map_context(ax)
        label = "campo giornaliero originale" if ti in (0, 4) else "interpolato 50% + 50%"
        ax.set_title(f"{pd.Timestamp(targets[ti]):%d/%m %H:%M} UTC · {label}\nTemperatura a 1 m", fontsize=11)
        fig.colorbar(im, ax=ax, orientation="horizontal", shrink=.8, pad=.04, label="Temperatura (°C) · scala 13–30")

    ax = fig.add_subplot(grid[1, 0], projection=CRS)
    im = ax.pcolormesh(lon, lat, delta_surface, shading="auto", cmap="RdBu_r", vmin=-2, vmax=2, transform=CRS)
    map_context(ax)
    ax.set_title("Variazione a 1 m nelle sole 24 ore\nDifferenza tra i due campi originali consecutivi", fontsize=11)
    fig.colorbar(im, ax=ax, orientation="horizontal", shrink=.8, pad=.04, extend="both", label="Delta T (°C) · scala −2 / +2")

    ax = fig.add_subplot(grid[1, 1])
    colors = ["#126b85", "#62a5a4", "#111111", "#dc9844", "#b53637"]
    for ti, color in enumerate(colors):
        label = pd.Timestamp(targets[ti]).strftime("%d/%m %H:%M")
        label += " · originale" if ti in (0, 4) else " · interpolato"
        ax.plot(profiles.isel(time=ti), fields.depth, color=color, ls="-" if ti in (0, 4) else "--", lw=1.8, label=label)
    ax.set(xlabel="Temperatura (°C)", ylabel="Profondità (m)", ylim=(153, 0), xlim=(13, 30),
           title=f"Colonna fissa P · {probe_lon:.2f}°E, {probe_lat:.2f}°N\nNessuna media spaziale o sull'intera giornata")
    ax.legend(fontsize=8); ax.grid(alpha=.2)

    ax = fig.add_subplot(grid[1, 2])
    anomaly = profiles - profiles.isel(time=0)
    im = ax.pcolormesh(targets, fields.depth, anomaly.T, shading="nearest", cmap="RdBu_r", vmin=-2, vmax=2)
    ax.axvline(targets[2], color="black", ls=":", lw=1)
    ax.set(ylim=(153, 0), xlim=(targets[0], targets[-1]), ylabel="Profondità (m)",
           title="P: variazione rispetto al campo originale iniziale\nMezzanotte (linea tratteggiata) = interpolazione 50/50")
    ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0, 6, 12, 18]))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m\n%H:%M"))
    fig.colorbar(im, ax=ax, orientation="horizontal", shrink=.8, pad=.04, extend="both", label="Delta T (°C) · scala −2 / +2")
    fig.suptitle(f"Solo 4DMED | prova di 24 ore: {pd.Timestamp(targets[0]):%d/%m/%Y %H} UTC → {pd.Timestamp(targets[-1]):%d/%m/%Y %H} UTC\nDue soli campi originali; mezzanotte è il punto a metà. Gli orari intermedi sono interpolati, non nuove osservazioni.", fontsize=15)
    fig.supxlabel("Fascia fissa di 200 km dell'intera traccia; rosso = tratto del giorno. Griglia conservata. Nessuna estrapolazione o riempimento dei mancanti.", fontsize=10)
    stem = f"single_day_4dmed_{args.day}"
    figure_path = ROOT / f"{stem}.png"
    fig.savefig(figure_path, dpi=150); plt.close(fig)
    summary = {
        "source_file": str(filename.relative_to(ROOT)), "source": "4DMED temperature only",
        "native_times_utc": [str(t) for t in needed], "output_frames": provenance,
        "method": "Linear interpolation between exactly two daily fields spanning 24 hours; originals preserved at both noons; no temporal mean",
        "limitations": "Interpolated values are not subdaily observations; daily timestamp does not imply an instantaneous measurement; no inference of within-day dynamics",
        "fixed_roi": "Union of 200 km disks along entire Ianos track; no spatial aggregation",
        "fixed_surface_cells": int(surface_valid.sum()),
        "probe": {"longitude": float(probe_lon), "latitude": float(probe_lat), "selection_track_time_utc": str(targets[2]), "distance_from_track_km": float(distance[chosen]/1000)},
        "depths_m": fields.depth.values.tolist(), "probe_temperature_C": profiles.values.tolist(),
        "surface_delta_range_C": [float(delta_surface.min()), float(delta_surface.max())],
        "figure": figure_path.name,
    }
    (ROOT / f"{stem}.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"figure": str(figure_path), "frames": provenance, "probe": summary["probe"]}, indent=2))


if __name__ == "__main__":
    main()
