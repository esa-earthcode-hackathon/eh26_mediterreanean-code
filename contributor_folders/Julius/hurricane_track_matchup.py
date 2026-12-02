"""
hurricane_track_matchup.py
==========================

Match an hourly hurricane track (time, lat, lon, central pressure) with daily
L4 (gap-free) gridded fields on the same 4 km lat/lon grid, e.g. Chl-a, SST,
salinity, with or without a depth dimension (e.g. 3 m ... 150 m).

For every track point a circle is centred on the storm position; its radius is
computed from the central pressure (lower pressure -> stronger storm). All
pixels inside the circle are averaged AT EACH DEPTH LEVEL (profile), and
optionally also over depth layers (thickness-weighted, e.g. 0-50 m, 50-150 m).

Main function:  track_grid_matchup(track, datasets, ...)

Requirements: numpy, pandas, xarray
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import xarray as xr

EARTH_RADIUS_KM = 6371.0


# ---------------------------------------------------------------------------
# Radius from central pressure
# ---------------------------------------------------------------------------
def radius_linear(p, lat=None, p_weak=1005.0, p_strong=920.0, r_min=50.0, r_max=300.0):
    """Linear: p >= p_weak -> r_min ; p <= p_strong -> r_max (km)."""
    frac = np.clip((p_weak - np.asarray(p, float)) / (p_weak - p_strong), 0.0, 1.0)
    return r_min + frac * (r_max - r_min)


def radius_rmw(p, lat, p_env=1010.0, rmw_factor=3.0, r_min=30.0):
    """Pressure -> Vmax (Atkinson & Holliday 1977) -> RMW (Willoughby, Darling & Rahn 2006, eq. 7a),
    times rmw_factor. NB: RMW decreases with intensity."""
    dp = np.clip(p_env - np.asarray(p, float), 0.0, None)
    vmax_ms = 6.7 * dp ** 0.644 * 0.514444
    rmw = 46.4 * np.exp(-0.0155 * vmax_ms + 0.0169 * np.abs(np.asarray(lat, float)))
    return np.maximum(rmw_factor * rmw, r_min)


def radius_fixed(p, lat=None, r_fixed=200.0):
    return np.full(np.shape(p), float(r_fixed))


RADIUS_METHODS = {"linear": radius_linear, "rmw": radius_rmw, "fixed": radius_fixed}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _haversine_km(lat0, lon0, lat, lon):
    lat0, lon0, lat, lon = map(np.radians, (lat0, lon0, lat, lon))
    a = (np.sin((lat - lat0) / 2) ** 2
         + np.cos(lat0) * np.cos(lat) * np.sin((lon - lon0) / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(a))


def _to_grid_lon(lon, grid_lon):
    lon = np.asarray(lon, float)
    return np.mod(lon, 360.0) if np.nanmax(grid_lon) > 180 else ((lon + 180) % 360) - 180


def _slice(coord, lo, hi):
    return slice(lo, hi) if coord[0] <= coord[-1] else slice(hi, lo)


def _layer_weights(depth, top, bottom):
    """Thickness of each level's cell inside [top, bottom] (cell edges at mid-points)."""
    depth = np.asarray(depth, float)
    edges = np.concatenate([[max(0.0, depth[0] - (depth[1] - depth[0]) / 2)],
                            (depth[:-1] + depth[1:]) / 2,
                            [depth[-1] + (depth[-1] - depth[-2]) / 2]])
    return np.clip(np.minimum(edges[1:], bottom) - np.maximum(edges[:-1], top), 0, None)


def _merge_inputs(datasets, grid_lat, grid_lon):
    """Accept one Dataset, a DataArray, or a dict/list of them -> one Dataset."""
    if isinstance(datasets, xr.Dataset):
        return datasets
    if isinstance(datasets, xr.DataArray):
        return datasets.to_dataset(name=datasets.name or "var")
    items = datasets.items() if isinstance(datasets, dict) else enumerate(datasets)
    parts = []
    for key, d in items:
        if isinstance(d, xr.DataArray):
            d = d.to_dataset(name=key if isinstance(key, str) else (d.name or f"var{key}"))
        parts.append(d)
    # same grid assumed; "override" avoids float round-off mismatches in lat/lon
    return xr.merge(parts, join="override", compat="override")


# ---------------------------------------------------------------------------
# Main function
# ---------------------------------------------------------------------------
def track_grid_matchup(track: pd.DataFrame,
                       datasets,
                       variables: list[str] | None = None,
                       radius_method="linear",
                       radius_kwargs: dict | None = None,
                       lags_days=(0,),
                       depth_layers: list[tuple[float, float]] | None = None,
                       depth_range: tuple[float, float] | None = None,
                       log_vars=(),
                       area_weighted=True,
                       time_col="time", lat_col="lat", lon_col="lon", pres_col="pressure",
                       grid_time="time", grid_lat="lat", grid_lon="lon", grid_depth="depth"):
    """
    Average gridded fields inside a pressure-dependent circle around each
    hurricane track point, at every depth level.

    Parameters
    ----------
    track : DataFrame with columns time, lat, lon, pressure [hPa] (hourly).
    datasets : xr.Dataset, xr.DataArray, or dict/list of them, all on the same
        daily lat/lon grid, e.g. {"chl": ds_chl["chl"], "sst": ds_sst["thetao"],
        "so": ds_sal["so"]}. Variables may be 3-D (time, lat, lon) or
        4-D (time, depth, lat, lon).
    variables : subset of variables to use (default: all).
    radius_method : "linear" | "rmw" | "fixed" | callable f(pressure, lat) -> km.
    radius_kwargs : parameters of the radius function, e.g. dict(r_max=250).
    lags_days : day offsets relative to the day of passage,
        e.g. range(-7, 15) -> 7 days before to 14 days after.
    depth_layers : optional list of (top, bottom) in m, e.g. [(0, 50), (50, 150)]:
        adds thickness-weighted layer means (depth = "top-bottom").
    depth_range : optional (min, max) depth to keep, e.g. (0, 150).
    log_vars : variables averaged in log10 space (geometric mean), e.g. ("chl",).
    area_weighted : weight pixels by cos(lat) (equal-angle grid cell area).

    Returns
    -------
    (profiles, layers)
    profiles : long DataFrame, one row per track point x lag x variable x depth
        (depth = NaN for 2-D variables) with mean, median, std, n_pixels.
    layers   : same for depth layers (None if depth_layers is None).
    """
    radius_kwargs = radius_kwargs or {}
    ds = _merge_inputs(datasets, grid_lat, grid_lon)
    variables = variables or list(ds.data_vars)
    ds = ds[variables]
    if depth_range is not None and grid_depth in ds.dims:
        ds = ds.sel({grid_depth: slice(*depth_range)})

    # --- track preparation -------------------------------------------------
    tr = track[[time_col, lat_col, lon_col, pres_col]].copy()
    tr.columns = ["time", "lat", "lon", "pressure"]
    tr["time"] = pd.to_datetime(tr["time"])
    tr = tr.sort_values("time").reset_index(drop=True)
    tr["point_id"] = np.arange(len(tr))
    rfun = RADIUS_METHODS[radius_method] if isinstance(radius_method, str) else radius_method
    tr["radius_km"] = rfun(tr["pressure"].values, tr["lat"].values, **radius_kwargs)
    glat, glon = ds[grid_lat].values, ds[grid_lon].values
    tr["lon_grid"] = _to_grid_lon(tr["lon"].values, glon)
    tr["date"] = tr["time"].dt.floor("D")

    grid_dates = pd.DatetimeIndex(pd.to_datetime(ds[grid_time].values)).floor("D")
    day_pos = {d: i for i, d in enumerate(grid_dates)}

    depth = ds[grid_depth].values if grid_depth in ds.dims else None
    if depth_layers and depth is not None:
        layer_w = {f"{t:g}-{b:g}": _layer_weights(depth, t, b) for t, b in depth_layers}
    else:
        layer_w = {}

    meta_cols = ["point_id", "time", "lat", "lon", "pressure", "radius_km"]
    prof_rows, layer_rows = [], []

    for lag in lags_days:
        target = tr["date"] + pd.Timedelta(days=int(lag))
        for tdate, pts in tr.groupby(target):
            if tdate not in day_pos:
                continue  # outside the data period -> rows simply absent
            # one read per day: bounding box around all circles of that day
            rmax = pts["radius_km"].max()
            dlat = rmax / 111.0 + 0.1
            dlon = rmax / (111.0 * np.cos(np.radians(min(89, pts["lat"].abs().max() + dlat)))) + 0.1
            sub = ds.isel({grid_time: day_pos[tdate]}).sel({
                grid_lat: _slice(glat, pts["lat"].min() - dlat, pts["lat"].max() + dlat),
                grid_lon: _slice(glon, pts["lon_grid"].min() - dlon, pts["lon_grid"].max() + dlon),
            }).load()
            if sub[grid_lat].size == 0 or sub[grid_lon].size == 0:
                continue
            LON, LAT = np.meshgrid(sub[grid_lon].values, sub[grid_lat].values)
            W = np.cos(np.radians(LAT)) if area_weighted else np.ones_like(LAT)

            # arrays as (depth, lat, lon); 2-D variables get a dummy depth axis
            fields = {}
            for v in variables:
                da = sub[v]
                if grid_depth in da.dims:
                    fields[v] = (da.transpose(grid_depth, grid_lat, grid_lon).values, True)
                else:
                    fields[v] = (da.transpose(grid_lat, grid_lon).values[None], False)

            for p in pts.itertuples(index=False):
                inside = _haversine_km(p.lat, p.lon_grid, LAT, LON) <= p.radius_km
                if not inside.any():
                    continue
                w_in = W[inside]
                meta = {c: getattr(p, c) for c in meta_cols}
                meta.update(lag_day=lag, grid_date=tdate)

                for v, (arr, has_depth) in fields.items():
                    vals = arr[:, inside]                       # (n_depth, n_pix)
                    is_log = v in log_vars
                    if is_log:
                        vals = np.where(vals > 0, np.log10(vals), np.nan)
                    ok = np.isfinite(vals)                       # land / below seafloor
                    wv = np.where(ok, w_in[None, :], 0.0)
                    n = ok.sum(axis=1)
                    with np.errstate(invalid="ignore", divide="ignore"):
                        mean = np.nansum(vals * wv, axis=1) / wv.sum(axis=1)
                        sd = np.sqrt(np.nansum(wv * (vals - mean[:, None]) ** 2, axis=1)
                                     / wv.sum(axis=1))
                        med = np.nanmedian(np.where(ok, vals, np.nan), axis=1) if ok.any() else np.full(len(n), np.nan)
                    if is_log:
                        mean, med = 10 ** mean, 10 ** med        # sd stays in log10 units
                    mean[n == 0] = np.nan

                    levels = depth if has_depth else [np.nan]
                    for k, z in enumerate(levels):
                        prof_rows.append({**meta, "variable": v, "depth": z,
                                          "mean": mean[k], "median": med[k], "std": sd[k],
                                          "std_is_log10": is_log, "n_pixels": int(n[k])})

                    # thickness-weighted layer means (from the profile means)
                    if has_depth:
                        prof_for_layer = np.log10(mean) if is_log else mean
                        for name, lw in layer_w.items():
                            good = np.isfinite(prof_for_layer) & (lw > 0)
                            val = (np.sum(prof_for_layer[good] * lw[good]) / lw[good].sum()
                                   if good.any() else np.nan)
                            layer_rows.append({**meta, "variable": v, "depth": name,
                                               "mean": 10 ** val if is_log else val,
                                               "n_levels": int(good.sum())})

    profiles = pd.DataFrame(prof_rows)
    if not profiles.empty:
        profiles = profiles.sort_values(["point_id", "variable", "lag_day", "depth"]).reset_index(drop=True)
    layers = pd.DataFrame(layer_rows) if layer_w else None
    if layers is not None and not layers.empty:
        layers = layers.sort_values(["point_id", "variable", "lag_day"]).reset_index(drop=True)
    return profiles, layers


def profiles_to_xarray(profiles: pd.DataFrame, stat="mean") -> xr.Dataset:
    """Long table -> Dataset with dims (point_id, lag_day, depth), one var per variable.
    Handy for plotting Hovmöller-type sections (depth vs lag) along the track."""
    out = {}
    for v, g in profiles.groupby("variable"):
        da = g.set_index(["point_id", "lag_day", "depth"])[stat].to_xarray()
        out[v] = da.squeeze("depth", drop=True) if da.sizes["depth"] == 1 and np.isnan(da.depth.values).all() else da
    ds = xr.Dataset(out)
    meta = profiles.drop_duplicates("point_id").set_index("point_id")
    for c in ["time", "lat", "lon", "pressure", "radius_km"]:
        ds[c] = ("point_id", meta.loc[ds.point_id.values, c].values)
    return ds


# ---------------------------------------------------------------------------
# Example with synthetic data
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    rng = np.random.default_rng(1)

    # hourly track
    t = pd.date_range("2024-09-01", periods=96, freq="h")
    track = pd.DataFrame({"time": t,
                          "lat": np.linspace(20, 28, 96),
                          "lon": np.linspace(-70, -80, 96),
                          "pressure": np.r_[np.linspace(1005, 930, 60), np.linspace(930, 990, 36)]})

    # daily L4 fields, 4 km, depth 3-150 m
    days = pd.date_range("2024-08-25", "2024-09-20", freq="D")
    lat = np.arange(15, 33, 0.036)
    lon = np.arange(-85, -65, 0.036)
    depth = np.array([3, 5, 10, 15, 20, 30, 40, 50, 60, 75, 90, 100, 125, 150], float)
    shp = (len(days), len(depth), len(lat), len(lon))
    temp = (29 - 0.08 * depth[None, :, None, None] - 0.1 * (lat[None, None, :, None] - 15)
            + rng.normal(0, 0.1, shp)).astype("float32")
    chl = np.exp(np.log(0.05) + 1.2 * np.exp(-((depth - 90) / 25) ** 2)[None, :, None, None]
                 + rng.normal(0, 0.1, shp)).astype("float32")
    sal = (36.5 + 0.002 * depth[None, :, None, None] + rng.normal(0, 0.02, shp)).astype("float32")
    coords = {"time": days, "depth": depth, "lat": lat, "lon": lon}
    dims = ("time", "depth", "lat", "lon")
    ds_chl = xr.DataArray(chl, coords, dims, name="chl")
    ds_temp = xr.DataArray(temp, coords, dims, name="temp")
    ds_sal = xr.DataArray(sal, coords, dims, name="sal")

    profiles, layers = track_grid_matchup(
        track,
        {"chl": ds_chl, "temp": ds_temp, "sal": ds_sal},
        radius_method="linear",
        radius_kwargs=dict(p_weak=1005, p_strong=920, r_min=50, r_max=300),
        lags_days=range(-3, 8),
        depth_layers=[(0, 10), (0, 50), (50, 150), (0, 150)],
        log_vars=("chl",),
    )
    print(profiles.head(15).to_string())
    print(layers.head(8).to_string())
    print(profiles_to_xarray(profiles))
