"""Daily ocean matchup using observed medicane RMW (Daniele's copy).

R = rmw_factor * RMW. Supply rmw_km on the track, or storm=... to use
Sebastianelli et al. (2026), Table 2. No pressure-to-wind/RMW regression.
See medicane_rmw.py and README_rmw.md for sources and interpolation policy.

Default thinning compares circles within the same UTC day, retaining
repeated exposure on subsequent days. This reduces spatial redundancy;
it does not prove statistical independence. target_overlap=None keeps all
supported track points. All geometry/averaging remains spherical in km.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
import xarray as xr

try:  # Both package imports and notebook/script imports from this directory.
    from .medicane_rmw import (medicane_radius, load_sebastianelli_rmw,
        attach_sebastianelli_rmw, prepare_track, RADIUS_COLUMNS, PROVENANCE_COLUMNS)
except ImportError:
    from medicane_rmw import (medicane_radius, load_sebastianelli_rmw,
        attach_sebastianelli_rmw, prepare_track, RADIUS_COLUMNS, PROVENANCE_COLUMNS)

EARTH_RADIUS_KM = 6371.0


# ===========================================================================
# Geometry helpers
# ===========================================================================
def _haversine_km(lat0, lon0, lat, lon):
    """Great-circle distance (km) from (lat0, lon0) to arrays of points."""
    lat0, lon0, lat, lon = map(np.radians, (lat0, lon0, lat, lon))
    a = (np.sin((lat - lat0) / 2) ** 2
         + np.cos(lat0) * np.cos(lat) * np.sin((lon - lon0) / 2) ** 2)
    return 2 * EARTH_RADIUS_KM * np.arcsin(np.sqrt(np.clip(a, 0, 1)))


def circle_overlap_fraction(d, r1, r2):
    """
    Overlap of two circles (radii r1, r2, centre distance d; same units),
    as a fraction of the SMALLER circle's area (0 = disjoint, 1 = the smaller
    circle lies entirely inside the larger one). Vectorised.

    Lens area (standard formula):
      A = r1^2 acos((d^2 + r1^2 - r2^2) / (2 d r1))
        + r2^2 acos((d^2 + r2^2 - r1^2) / (2 d r2))
        - 0.5 sqrt((-d + r1 + r2)(d + r1 - r2)(d - r1 + r2)(d + r1 + r2))
    For equal radii r, spacing d = 0.81 r -> 50 %, 1.07 r -> 35 %,
    1.17 r -> 30 %, 1.27 r -> 25 %.
    """
    d, r1, r2 = np.broadcast_arrays(np.asarray(d, float), np.asarray(r1, float),
                                    np.asarray(r2, float))
    rs, rl = np.minimum(r1, r2), np.maximum(r1, r2)
    out = np.zeros(d.shape)
    inside = d <= rl - rs                    # smaller circle fully inside
    out[inside] = 1.0
    part = (d < r1 + r2) & ~inside           # partial overlap
    if part.any():
        dd, a, b = d[part], r1[part], r2[part]
        c1 = np.clip((dd ** 2 + a ** 2 - b ** 2) / (2 * dd * a), -1, 1)
        c2 = np.clip((dd ** 2 + b ** 2 - a ** 2) / (2 * dd * b), -1, 1)
        k = np.clip((-dd + a + b) * (dd + a - b) * (dd - a + b) * (dd + a + b), 0, None)
        lens = a ** 2 * np.arccos(c1) + b ** 2 * np.arccos(c2) - 0.5 * np.sqrt(k)
        out[part] = lens / (np.pi * rs[part] ** 2)
    return out


def thin_track(track, target_overlap=0.30, interp_minutes=None, check_all_kept=True,
               rmw_factor=3.0, time_col="time", lat_col="lat", lon_col="lon",
               pres_col="pressure", verbose=True, *, storm=None, rmw_phase="all",
               max_rmw_gap_hours=36.0, overlap_scope="day", missing_rmw="drop"):
    """Keep spatially separated sampling disks, by UTC day (default) or globally.

    track needs time/lat/lon plus rmw_km, or storm=<Table 2 event>.
    Pressure is optional metadata. RMW is never inferred from pressure.
    rmw_phase: all/symmetric/mature/tlc; filters Table 2 reported flags.
    max_rmw_gap_hours: largest allowed interpolation gap, default 36 h;
    outside observations RMW is missing. missing_rmw: drop with warning, or raise.
    Optional interp_minutes densifies geometry before RMW assignment.
    check_all_kept compares all previously kept circles in overlap_scope;
    False compares only the last in that scope. overlap_max refers to this
    comparison; overlap_prev always refers to the previous kept point, even
    across days (so it may exceed target_overlap at a day boundary).

    Returns (kept_track, daily_report), preserving RMW provenance and the
    2x/5x scenario radii. Scenario bounds are not confidence intervals.
    """
    if not np.isfinite(target_overlap) or not 0 <= target_overlap <= 1:
        raise ValueError("target_overlap must be between 0 and 1")
    if overlap_scope not in ("day", "all"):
        raise ValueError("overlap_scope must be day or all")
    tr = prepare_track(track, storm=storm, rmw_phase=rmw_phase,
                       max_rmw_gap_hours=max_rmw_gap_hours, rmw_factor=rmw_factor,
                       missing_rmw=missing_rmw, interp_minutes=interp_minutes,
                       time_col=time_col, lat_col=lat_col, lon_col=lon_col, pres_col=pres_col)
    lat, lon, r = (tr[c].to_numpy() for c in ("lat", "lon", "radius_km"))
    dates = tr.time.dt.floor("D").to_numpy()
    kept, overlap_prev, overlap_max, dist_prev = [], [], [], []
    for i in range(len(tr)):
        refs = [j for j in kept if overlap_scope == "all" or dates[j] == dates[i]]
        if not check_all_kept:
            refs = refs[-1:]
        if refs:
            d = _haversine_km(lat[i], lon[i], lat[refs], lon[refs])
            max_overlap = float(circle_overlap_fraction(d, r[i], r[refs]).max())
            if max_overlap > target_overlap:
                continue
        else:
            max_overlap = np.nan
        if kept:
            j = kept[-1]
            distance = float(_haversine_km(lat[i], lon[i], lat[j], lon[j]))
            previous = float(circle_overlap_fraction(distance, r[i], r[j]))
        else:
            distance = previous = np.nan
        kept.append(i)
        dist_prev.append(distance)
        overlap_prev.append(previous)
        overlap_max.append(max_overlap)
    out = tr.iloc[kept].reset_index(drop=True)
    out["dist_prev_km"] = dist_prev
    out["dt_prev_h"] = out.time.diff() / pd.Timedelta(hours=1)
    out["overlap_prev"] = overlap_prev
    out["overlap_max"] = overlap_max
    daily = (out.assign(date=out.time.dt.floor("D")).groupby("date")
             .agg(n_points=("time", "size"),
                  overlap_prev_mean=("overlap_prev", "mean"),
                  overlap_prev_min=("overlap_prev", "min"),
                  overlap_prev_max=("overlap_prev", "max"),
                  overlap_max_any=("overlap_max", "max"),
                  radius_km_mean=("radius_km", "mean")))
    if verbose:
        print(f"Kept {len(out)} of {len(tr)} RMW-supported points; "
              f"overlap <= {target_overlap:.0%} within scope={overlap_scope!r}.")
        print(daily.round(3).to_string())
    return out, daily


# ===========================================================================
# Matchup helpers
# ===========================================================================
def _to_grid_lon(lon, grid_lon):
    """Track longitudes in the grid convention (0..360 or -180..180)."""
    lon = np.asarray(lon, float)
    return np.mod(lon, 360.0) if np.nanmax(grid_lon) > 180 else ((lon + 180) % 360) - 180


def _slice(coord, lo, hi):
    """Slice valid for ascending or descending coordinates."""
    return slice(lo, hi) if coord[0] <= coord[-1] else slice(hi, lo)


def _layer_weights(depth, top, bottom):
    """Thickness of each level's cell inside [top, bottom] (cell edges at mid-points)."""
    depth = np.asarray(depth, float)
    edges = np.concatenate([[max(0.0, depth[0] - (depth[1] - depth[0]) / 2)],
                            (depth[:-1] + depth[1:]) / 2,
                            [depth[-1] + (depth[-1] - depth[-2]) / 2]])
    return np.clip(np.minimum(edges[1:], bottom) - np.maximum(edges[:-1], top), 0, None)


def _merge_inputs(datasets):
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


def track_grid_matchup(track: pd.DataFrame,
                       datasets,
                       variables: list[str] | None = None,
                       target_overlap=0.30,
                       interp_minutes=None,
                       check_all_kept=True,
                       rmw_factor=3.0,
                       lags_days=(0,),
                       depth_layers: list[tuple[float, float]] | None = None,
                       depth_range: tuple[float, float] | None = None,
                       log_vars=(),
                       area_weighted=True,
                       time_col="time", lat_col="lat", lon_col="lon", pres_col="pressure",
                       grid_time="time", grid_lat="lat", grid_lon="lon", grid_depth="depth",
                       verbose=True, *, storm=None, rmw_phase="all",
                       max_rmw_gap_hours=36.0, overlap_scope="day", missing_rmw="drop"):
    """
    Thin the track by circle overlap, then average gridded fields inside a
    circle of radius rmw_factor * RMW around each kept point, at every depth.

    Parameters
    ----------
    track : DataFrame with time, lat, lon and rmw_km (or specify storm).
        pressure [hPa] is optional metadata; it never determines the radius.
    datasets : xr.Dataset, xr.DataArray, or dict/list of them, all on the same
        daily lat/lon grid, e.g. {"chl": ds_chl["chl"], "temp": ds_t["thetao"],
        "sal": ds_s["so"]}. Variables may be 3-D (time, lat, lon) or
        4-D (time, depth, lat, lon).
    variables : subset of variables to use (default: all).
    target_overlap, interp_minutes, check_all_kept : track thinning, see
        thin_track(). target_overlap=None -> no thinning (all points used).
    rmw_factor : R = k * RMW (default 3); 2x/5x are sensitivity scenarios.
    storm, rmw_phase, max_rmw_gap_hours, overlap_scope, missing_rmw :
        see thin_track(). No extrapolation or pressure-based fallback.
    lags_days : day offsets relative to the day of passage,
        e.g. range(-7, 15) -> 7 days before to 14 days after.
    depth_layers : optional list of (top, bottom) in m, e.g. [(0, 50), (50, 150)]:
        adds thickness-weighted layer means (depth = "top-bottom").
    depth_range : optional (min, max) depth to keep, e.g. (0, 150).
    log_vars : variables averaged in log10 space (geometric mean), e.g. ("chl",).
    area_weighted : weight pixels by cos(lat) (equal-angle grid cell area).

    Returns
    -------
    (profiles, layers, thinning)
    profiles : long DataFrame, one row per kept point x lag x variable x depth
        (depth = NaN for 2-D variables) with mean, median, std, n_pixels, plus
        vmax_ms, rmw_km, radius_km and overlap_prev of the track point.
    layers   : same for depth layers (None if depth_layers is None).
    thinning : (kept_track, daily_report) from thin_track(), or None.
    """
    ds = _merge_inputs(datasets)
    variables = variables or list(ds.data_vars)
    ds = ds[variables]
    if depth_range is not None and grid_depth in ds.dims:
        ds = ds.sel({grid_depth: slice(*depth_range)})

    radius_args = dict(storm=storm, rmw_phase=rmw_phase,
                       max_rmw_gap_hours=max_rmw_gap_hours,
                       rmw_factor=rmw_factor, missing_rmw=missing_rmw)
    if target_overlap is not None:
        tr, daily = thin_track(track, target_overlap=target_overlap,
                               interp_minutes=interp_minutes, check_all_kept=check_all_kept,
                               overlap_scope=overlap_scope, time_col=time_col,
                               lat_col=lat_col, lon_col=lon_col, pres_col=pres_col,
                               verbose=verbose, **radius_args)
        thinning = (tr.copy(), daily)
    else:
        tr = prepare_track(track, interp_minutes=interp_minutes, time_col=time_col,
                           lat_col=lat_col, lon_col=lon_col, pres_col=pres_col, **radius_args)
        tr["overlap_prev"] = np.nan
        thinning = None
    tr = tr.reset_index(drop=True)
    tr["point_id"] = np.arange(len(tr))

    glat, glon = ds[grid_lat].values, ds[grid_lon].values
    tr["lon_grid"] = _to_grid_lon(tr["lon"].values, glon)
    # daily product: a point belongs to the map of its calendar day
    tr["date"] = tr["time"].dt.floor("D")

    grid_dates = pd.DatetimeIndex(pd.to_datetime(ds[grid_time].values, utc=True)).tz_localize(None).floor("D")
    if grid_dates.has_duplicates:
        raise ValueError("Expected one ocean grid per UTC day; aggregate subdaily fields first")
    day_pos = {d: i for i, d in enumerate(grid_dates)}

    depth = ds[grid_depth].values if grid_depth in ds.dims else None
    if depth_layers and depth is not None:
        layer_w = {f"{t:g}-{b:g}": _layer_weights(depth, t, b) for t, b in depth_layers}
    else:
        layer_w = {}

    meta_cols = ["point_id", "time", "lat", "lon", "pressure", "vmax_ms", "rmw_km",
                 "radius_km", "overlap_prev"]
    meta_cols += [c for c in RADIUS_COLUMNS + PROVENANCE_COLUMNS if c not in meta_cols]
    prof_rows, layer_rows = [], []

    for lag in lags_days:
        target = tr["date"] + pd.Timedelta(days=int(lag))
        for tdate, pts in tr.groupby(target):
            if tdate not in day_pos:
                continue  # outside the data period -> rows simply absent

            # One read per day: bounding box around all circles of that day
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
            # cell area on an equal-angle grid is proportional to cos(lat)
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
                # pixels inside the circle (great-circle distance)
                inside = _haversine_km(p.lat, p.lon_grid, LAT, LON) <= p.radius_km
                if not inside.any():
                    continue
                w_in = W[inside]
                meta = {c: getattr(p, c) for c in meta_cols}
                meta.update(lag_day=lag, grid_date=tdate)

                for v, (arr, has_depth) in fields.items():
                    vals = arr[:, inside]                       # (n_depth, n_pix)
                    is_log = v in log_vars
                    if is_log:                                   # geometric mean for Chl-a
                        vals = np.where(vals > 0, np.log10(vals), np.nan)
                    ok = np.isfinite(vals)                       # land / below seafloor
                    wv = np.where(ok, w_in[None, :], 0.0)
                    n = ok.sum(axis=1)
                    with np.errstate(invalid="ignore", divide="ignore"):
                        mean = np.nansum(vals * wv, axis=1) / wv.sum(axis=1)
                        sd = np.sqrt(np.nansum(wv * (vals - mean[:, None]) ** 2, axis=1)
                                     / wv.sum(axis=1))
                        med = (np.nanmedian(np.where(ok, vals, np.nan), axis=1)
                               if ok.any() else np.full(len(n), np.nan))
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
    return profiles, layers, thinning


def profiles_to_xarray(profiles: pd.DataFrame, stat="mean") -> xr.Dataset:
    """Long table -> Dataset with dims (point_id, lag_day, depth), one var per variable.
    Handy for plotting sections (depth vs lag) along the track."""
    out = {}
    for v, g in profiles.groupby("variable"):
        # A NaN depth is metadata for a surface field, not a valid MultiIndex
        # level. Convert surface variables directly without a depth axis.
        dims = ["point_id", "lag_day"]
        if g["depth"].notna().any():
            dims.append("depth")
        out[v] = g.set_index(dims)[stat].to_xarray()
    ds = xr.Dataset(out)
    meta = profiles.drop_duplicates("point_id").set_index("point_id")
    for c in dict.fromkeys(["time", "lat", "lon", "pressure", "vmax_ms", "overlap_prev"]
                           + RADIUS_COLUMNS + PROVENANCE_COLUMNS):
        ds[c] = ("point_id", meta.loc[ds.point_id.values, c].values)
    return ds


if __name__ == "__main__":
    observations = load_sebastianelli_rmw("Ianos")
    print(pd.concat([observations[["time", "vmax_ms"]],
                     medicane_radius(observations.rmw_km)], axis=1).to_string(index=False))
