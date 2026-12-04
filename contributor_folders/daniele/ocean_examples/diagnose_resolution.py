"""Inspect native daily columns and a small public three-hourly HYCOM sample.

Run with the ocean_examples virtual environment. The two existing local 4DMED
temperature subsets are required. --fetch-hycom downloads a single offshore column,
not the entire storm corridor. No temporal interpolation is used in the figures.
"""

import argparse
import json
import re
import xml.etree.ElementTree as ET

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import requests
import shapely
import xarray as xr
from pyproj import Geod

from download_and_plot import ROOT, CRS, basemap, load_geometry


HYCOM_URL = "https://tds.hycom.org/thredds/dodsC/GLBy0.08/expt_93.0/ts3z/2020"
HYCOM_PARAMS = {
    "variables": ["water_temp", "salinity"], "longitude_nearest": 18.48,
    "latitude_nearest": 35.48, "depth_range_m": [0, 150],
    "time_start": "2020-09-16T00:00:00", "time_end": "2020-09-16T21:00:00",
}
GEOD = Geod(ellps="WGS84")


def decode_hycom_ascii(text, metadata):
    """Decode a constrained DAP ASCII response, applying source packing metadata."""
    result = xr.Dataset()
    for name in HYCOM_PARAMS["variables"]:
        header = re.search(rf"{name}\.{name}\[(\d+)\]\[(\d+)\]\[1\]\[1\]\n", text)
        if header is None:
            raise ValueError(f"Missing single-column grid {name}")
        nt, nz = map(int, header.groups())
        block = text[header.end():].split(f"{name}.time", 1)[0]
        rows = re.findall(r"^\[(\d+)\]\[(\d+)\]\[0\],\s*(-?\d+)\s*$", block, re.M)
        if len(rows) != nt * nz or len({(t, z) for t, z, v in rows}) != nt * nz:
            raise ValueError(f"Incomplete grid {name}")
        packed = np.zeros((nt, nz, 1, 1), dtype=np.int16)
        for t, z, value in rows:
            packed[int(t), int(z), 0, 0] = int(value)
        attrs_text = re.search(rf"\b{name}\s*\{{(.*?)\}}", metadata, re.S).group(1)
        attrs = {}
        for kind, key, value in re.findall(r"(String|Int\d+|Float\d+)\s+(\w+)\s+([^;]+);", attrs_text):
            attrs[key] = value.strip('"') if kind == "String" else float(value)
        coords = {}
        for dim in ["time", "depth", "lat", "lon"]:
            match = re.search(rf"{name}\.{dim}\[\d+\]\n([^\n]+)", text)
            coords[dim] = np.fromstring(match.group(1), sep=",")
        da = xr.DataArray(packed, dims=("time", "depth", "lat", "lon"), coords=coords, attrs=attrs)
        result[name] = da
    time_meta = re.search(r"\btime\s*\{(.*?)\}", metadata, re.S).group(1)
    result.time.attrs["units"] = re.search(r'String units "([^"]+)"', time_meta).group(1)
    result.depth.attrs.update(units="m", positive="down")
    result.lat.attrs["units"] = "degrees_north"
    result.lon.attrs["units"] = "degrees_east"
    return xr.decode_cf(result)


def fetch_hycom_column():
    # Explicit constraints avoid downloading whole fields or decoding the
    # auxiliary tau variable, whose units 'hours since analysis' are not CF dates.
    endpoint = "https://ncss.hycom.org/thredds/ncss/grid/GLBy0.08/expt_93.0/ts3z/2020/dataset.xml"
    response = requests.get(endpoint, timeout=30); response.raise_for_status()
    axes = {a.attrib["name"]: np.fromstring(a.find("values").text, sep=" ")
            for a in ET.fromstring(response.text).findall("axis")}
    response = requests.get(HYCOM_URL + ".das", timeout=30); response.raise_for_status()
    metadata = response.text
    time_meta = re.search(r"\btime\s*\{(.*?)\}", metadata, re.S).group(1)
    units = re.search(r'String units "([^"]+)"', time_meta).group(1)
    times = xr.decode_cf(xr.Dataset(coords={"time": ("time", axes["time"], {"units": units})})).time.values
    ti = np.flatnonzero((times >= np.datetime64(HYCOM_PARAMS["time_start"])) & (times <= np.datetime64(HYCOM_PARAMS["time_end"])))
    zi = np.flatnonzero((axes["depth"] >= 0) & (axes["depth"] <= 150))
    yi = int(np.argmin(abs(axes["lat"] - HYCOM_PARAMS["latitude_nearest"])))
    xi = int(np.argmin(abs(axes["lon"] - HYCOM_PARAMS["longitude_nearest"])))
    query = ",".join(f"{name}[{ti[0]}:1:{ti[-1]}][{zi[0]}:1:{zi[-1]}][{yi}:1:{yi}][{xi}:1:{xi}]" for name in HYCOM_PARAMS["variables"])
    response = requests.get(HYCOM_URL + ".ascii?" + query, timeout=120); response.raise_for_status()
    subset = decode_hycom_ascii(response.text, metadata)
    if not np.array_equal(subset.time.values, times[ti]):
        raise ValueError("Returned HYCOM times differ from requested times")
    subset.attrs.update(download_source=HYCOM_URL, opendap_constraint=query,
                        subset_note="Single offshore column; original packed values decoded with source metadata; auxiliary tau omitted")
    for variable in subset.variables.values():
        variable.encoding = {}
    subset.to_netcdf(ROOT / "data" / "ianos_hycom_3hourly_probe.nc", engine="h5netcdf")


def weighted_quantiles(values, weights, quantiles=(0.1, 0.5, 0.9)):
    order = np.argsort(values)
    v, w = values[order], weights[order]
    cdf = (np.cumsum(w) - 0.5 * w) / w.sum()
    return np.interp(quantiles, cdf, v)


def track_diagnostics(track):
    t = track.set_index("datetime_utc")
    assert t.index.is_unique and t.index.is_monotonic_increasing
    # Join by timestamp, not row number: this also handles missing track samples.
    later = t.copy()
    later.index -= pd.Timedelta(hours=24)
    pairs = t.join(later.rename(columns={c: c + "_24h" for c in later.columns}), how="inner")
    km = GEOD.inv(pairs.longitude, pairs.latitude,
                  pairs.longitude_24h, pairs.latitude_24h)[2] / 1000
    pairs["net_displacement_24h_km"] = km
    pairs.to_csv(ROOT / "track_displacement_24h.csv")
    calendar = {}
    for day in pd.date_range(t.index.min().ceil("D"), t.index.max().floor("D")):
        if day in pairs.index:
            calendar[day.isoformat()] = float(pairs.loc[day, "net_displacement_24h_km"])
    return {"track": "../ianos.csv", "method": "WGS84 endpoint geodesic distance, not path length",
            "rolling_24h_count": len(pairs), "rolling_24h_min_median_max_km": np.quantile(km, [0, .5, 1]).tolist(),
            "midnight_to_midnight_24h_km": calendar}


def daily_diagnostics(track):
    arrays = []
    for filename in ["ianos_temperature_3days.nc", "ianos_temperature_daily_track.nc"]:
        with xr.open_dataset(ROOT / "data" / filename, engine="h5netcdf") as ds:
            arrays.append(ds.to.load())
    temp = xr.concat(arrays, dim="time").sortby("time").drop_duplicates("time")
    assert np.all(np.diff(temp.time.values) == np.timedelta64(24, "h"))
    geometry = load_geometry()
    lon, lat = np.meshgrid(temp.longitude, temp.latitude)
    inside = shapely.contains_xy(geometry, lon, lat)
    common = inside & np.isfinite(temp.values).all(axis=(0, 1))
    assert common.any()
    data = temp.values[:, :, common]
    weights = np.cos(np.deg2rad(lat[common]))
    z = temp.depth.values
    delta = data[-1] - data[0]
    q_before = np.array([weighted_quantiles(v, weights) for v in data[0]])
    q_after = np.array([weighted_quantiles(v, weights) for v in data[-1]])
    q_delta = np.array([weighted_quantiles(v, weights) for v in delta])
    mean_delta = np.average(delta, weights=weights, axis=1)

    # Three fixed columns chosen by distance to the centre at successive noons.
    # Keep the SAME columns on every date; moving columns confound space and time.
    probes = []
    for label, date in zip("ABC", ["2020-09-15T12:00Z", "2020-09-16T12:00Z", "2020-09-17T12:00Z"]):
        centre = track.set_index("datetime_utc").loc[pd.Timestamp(date)]
        distance = GEOD.inv(np.full(common.sum(), centre.longitude), np.full(common.sum(), centre.latitude), lon[common], lat[common])[2]
        flat = np.argmin(distance)
        probes.append({"label": label, "longitude": float(lon[common][flat]),
                       "latitude": float(lat[common][flat]), "selection_track_time": date,
                       "distance_from_track_km": float(distance[flat] / 1000), "column_index": int(flat)})

    fig = plt.figure(figsize=(18, 11), layout="constrained")
    gs = fig.add_gridspec(2, 3)
    ax = fig.add_subplot(gs[0, 0], projection=CRS)
    map_delta = (temp.isel(time=-1, depth=0) - temp.isel(time=0, depth=0)).where(common)
    im = ax.pcolormesh(lon, lat, map_delta, vmin=-3, vmax=3, cmap="RdBu_r", transform=CRS, shading="auto")
    basemap(ax, geometry, (track.longitude, track.latitude))
    for p in probes:
        ax.plot(p["longitude"], p["latitude"], "ko", ms=4, transform=CRS, zorder=10)
        ax.text(p["longitude"]+.12, p["latitude"]+.10, p["label"], transform=CRS, zorder=10, fontweight="bold")
    ax.set_title("Variazione a 1 m: 19 meno 13 settembre")
    fig.colorbar(im, ax=ax, shrink=.75, label="Delta T (°C); estremi saturati a ±3")
    ax = fig.add_subplot(gs[0, 1])
    for q, color, label in [(q_before, "#c96d22", "13 settembre"), (q_after, "#2768a4", "19 settembre")]:
        ax.fill_betweenx(z, q[:, 0], q[:, 2], alpha=.16, color=color)
        ax.plot(q[:, 1], z, color=color, label=label)
    ax.set(xlabel="Temperatura (°C)", ylabel="Profondità (m)", ylim=(153, 0), title="Profili: mediana e intervallo spaziale 10–90%")
    ax.legend(); ax.grid(alpha=.2)
    ax = fig.add_subplot(gs[0, 2])
    ax.fill_betweenx(z, q_delta[:, 0], q_delta[:, 2], color="#735694", alpha=.2, label="10–90% delle variazioni locali")
    ax.plot(q_delta[:, 1], z, color="#735694", label="Mediana")
    ax.plot(mean_delta, z, "--", color="#333333", label="Media")
    ax.axvline(0, color="gray", lw=.7)
    ax.set(xlabel="Delta T: 19 meno 13 settembre (°C)", ylabel="Profondità (m)", ylim=(153, 0), title="La media nasconde risposte diverse")
    ax.legend(fontsize=8); ax.grid(alpha=.2)
    for col, p in enumerate(probes):
        ax = fig.add_subplot(gs[1, col])
        values = data[:, :, p["column_index"]]
        anomaly = values - values[0]
        im = ax.pcolormesh(temp.time.values, z, anomaly.T, shading="nearest", cmap="RdBu_r", vmin=-3, vmax=3)
        ax.set(ylim=(153, 0), ylabel="Profondità (m)", title=f"Colonna fissa {p['label']} · {p['longitude']:.2f}°E, {p['latitude']:.2f}°N")
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m"))
        ax.xaxis.set_major_locator(mdates.DayLocator())
        fig.colorbar(im, ax=ax, label="Delta T rispetto al 13/09 (°C)", shrink=.8)
    fig.suptitle("Ianos | struttura verticale e variabilità nella fascia di 200 km\n4DMED giornaliero, 13–19 settembre 2020 alle 12 UTC · nessuna interpolazione temporale", fontsize=16)
    fig.supxlabel("Supporto fisso: sole colonne valide a tutte le date e profondità (esclude bassi fondali). Quantili pesati per area; non sono intervalli di confidenza.", fontsize=10)
    fig.savefig(ROOT / "vertical_spatial_diagnostics.png", dpi=140)
    plt.close(fig)
    summary = {"timestamps": [str(t) for t in temp.time.values], "complete_columns": int(common.sum()),
               "depths_m": z.tolist(), "method": "Fixed complete-column mask; latitude-cosine area weights; local differences before quantiles; no temporal interpolation",
               "coverage_caveat": "Complete profiles to 153 m exclude shallow coastal water; not a whole-ROI surface statistic",
               "delta_mean_by_depth_C": mean_delta.tolist(), "delta_p10_p50_p90_by_depth_C": q_delta.tolist(),
               "surface_fraction_cooling": float(np.average(delta[0] < 0, weights=weights)),
               "fixed_probes": probes}
    return summary, temp


def hycom_diagnostics(temp, fetch=False):
    path = ROOT / "data" / "ianos_hycom_3hourly_probe.nc"
    if not path.exists() and fetch:
        fetch_hycom_column()
    if not path.exists():
        return {"downloaded": False}
    with xr.open_dataset(path, engine="h5netcdf") as ds:
        point = ds.sel(lon=18.5, lat=35.5, method="nearest").sel(depth=slice(0, 150)).load()
    steps = np.diff(point.time.values) / np.timedelta64(1, "h")
    assert np.all(steps == 3), "Missing or irregular HYCOM timesteps: inspect before plotting"
    assert bool(point.water_temp.notnull().all())
    daily = temp.sel(longitude=float(point.lon), latitude=float(point.lat), method="nearest")
    daily = daily.sel(time=slice(point.time.values[0], point.time.values[-1]))
    fig, axes = plt.subplots(2, 1, figsize=(13, 8), layout="constrained")
    for depth, color in [(0, "#ce702a"), (50, "#269578"), (100, "#3367ae")]:
        line = point.water_temp.sel(depth=depth)
        axes[0].plot(point.time, line, ".-", color=color, label=f"HYCOM {depth} m · 3 ore", ms=3)
        other = daily.sel(depth=max(depth, 1), method="nearest")
        axes[0].plot(other.time, other, "o--", color=color, alpha=.65, label=f"4DMED {float(other.depth):g} m · 24 ore", ms=4)
    axes[0].set(ylabel="Temperatura (°C)", title="Confronto esplorativo: prodotti e profondità diversi, non una validazione")
    axes[0].legend(ncol=3, fontsize=8); axes[0].grid(alpha=.2)
    delta = point.water_temp - point.water_temp.isel(time=0)
    vmax = max(1., float(np.nanmax(np.abs(delta.values))))
    im = axes[1].pcolormesh(point.time, point.depth, delta.T, shading="nearest", cmap="RdBu_r", vmin=-vmax, vmax=vmax)
    reference = pd.Timestamp(point.time.values[0]).strftime("%d/%m/%Y %H:%M UTC")
    axes[1].set(ylim=(150, 0), ylabel="Profondità (m)", title=f"HYCOM: variazione rispetto al {reference}")
    fig.colorbar(im, ax=axes[1], label="Delta T (°C)")
    for ax in axes:
        ax.xaxis.set_major_locator(mdates.HourLocator(interval=3)); ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m\n%H:%M"))
        ax.set_xlim(point.time.values[0], point.time.values[-1])
    fig.suptitle(f"Campione reale subgiornaliero | {float(point.lon):.2f}°E, {float(point.lat):.2f}°N\nHYCOM GOFS 3.1 / expt_93.0 · analisi con assimilazione, non misure indipendenti ogni 3 ore", fontsize=14)
    fig.savefig(ROOT / "hycom_subdaily_probe.png", dpi=150); plt.close(fig)
    return {"downloaded": True, "source_url": HYCOM_URL, "request": HYCOM_PARAMS,
            "file_bytes": path.stat().st_size, "count": point.sizes["time"], "step_hours": 3,
            "longitude": float(point.lon), "latitude": float(point.lat),
            "start": str(point.time.values[0]), "end": str(point.time.values[-1]),
            "four_dmed_comparison_longitude": float(daily.longitude), "four_dmed_comparison_latitude": float(daily.latitude),
            "note": "Single offshore column only; not a download of the whole buffer. Native decoded temperature and salinity retained in NetCDF."}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fetch-hycom", action="store_true")
    args = parser.parse_args()
    track = pd.read_csv(ROOT.parent / "ianos.csv", parse_dates=["datetime_utc"])
    summary = {"track": track_diagnostics(track)}
    summary["four_dmed"], temp = daily_diagnostics(track)
    summary["hycom"] = hycom_diagnostics(temp, args.fetch_hycom)
    (ROOT / "resolution_diagnostics.json").write_text(json.dumps(summary, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    print(json.dumps({"track": summary["track"], "hycom": summary["hycom"], "surface_delta_p10_p50_p90": summary["four_dmed"]["delta_p10_p50_p90_by_depth_C"][0]}, indent=2))


if __name__ == "__main__":
    main()
