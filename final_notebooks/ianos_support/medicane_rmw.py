"""Observed medicane RMW and exploratory ocean sampling radii.

Source: Sebastianelli et al. (2026), Table 2, p. 6,
doi:10.1016/j.atmosres.2025.108734. CSV flags transcribe reported X marks;
a zero means not marked, not proof of absence. Table values are not clipped.

R = k * RMW is an analysis choice. The 2--5 sensitivity range is motivated
by the radial domains in Aksoy et al. (2017), sections 5.2--5.4,
doi:10.1002/2017MS000977, not a calibrated medicane impact boundary.
"""
from __future__ import annotations

from pathlib import Path
import warnings

import numpy as np
import pandas as pd

RMW_SOURCE = "Sebastianelli et al. 2026; Table 2; doi:10.1016/j.atmosres.2025.108734"
RADIUS_COLUMNS = ["rmw_km", "rmw_factor", "radius_km", "radius_2rmw_km", "radius_5rmw_km"]
PROVENANCE_COLUMNS = ["rmw_source", "rmw_method", "rmw_time_left", "rmw_time_right"]


def _utc_naive(values):
    """Normalize to UTC, stored without tz for xarray daily-grid compatibility."""
    out = pd.DatetimeIndex(pd.to_datetime(values, utc=True))
    if out.hasnans:
        raise ValueError("Times must not contain NaT.")
    return out.tz_localize(None)


def load_sebastianelli_rmw(storm=None, phase="all"):
    """Read all 44 overpasses, optionally selecting one storm and reported phase.

    phase: all, symmetric, mature, or tlc. These are distinct Table 2 flags.
    Helios is NOT included in the paper. All returned times are UTC-naive.
    """
    flags = {"symmetric": "nearly_symmetric_reported",
             "mature": "mature_phase_reported", "tlc": "tlc_reported"}
    if phase not in ("all", *flags):
        raise ValueError("phase must be all, symmetric, mature, or tlc")
    obs = pd.read_csv(Path(__file__).with_name("sebastianelli2026_rmw.csv"))
    obs["time"] = _utc_naive(obs["time"])
    for col in flags.values():
        obs[col] = obs[col].astype(bool)
    if storm is not None:
        select = obs["storm"].str.casefold() == str(storm).strip().casefold()
        if not select.any():
            raise ValueError(f"No Table 2 RMW for {storm!r}. Available: {', '.join(obs.storm.unique())}")
        obs = obs.loc[select]
    if phase != "all":
        obs = obs.loc[obs[flags[phase]]]
    obs = obs.sort_values(["storm", "time"]).reset_index(drop=True)
    obs["rmw_source"] = RMW_SOURCE
    return obs


def medicane_radius(rmw_km, rmw_factor=3.0):
    """Compute R=k*RMW [km] from supplied RMW, with 2x/5x sensitivity bounds.

    Accepts a scalar or 1-D array. NaN RMW stays NaN (missing observation).
    Rejects nonpositive/infinite RMW or k. k=3 is a configurable analysis
    default, not a coefficient estimated in either cited paper. Bounds are
    scenario radii, NOT statistical confidence intervals. Pressure is unused.
    """
    r = np.atleast_1d(np.asarray(rmw_km, dtype=float))
    if r.ndim != 1 or np.any(np.isinf(r) | (r <= 0)):
        raise ValueError("rmw_km must be a scalar/1-D array of positive km or NaN")
    k = np.asarray(rmw_factor, dtype=float)
    if k.ndim != 0 or not np.isfinite(k) or k <= 0:
        raise ValueError("rmw_factor must be a finite positive scalar")
    return pd.DataFrame({"rmw_km": r, "rmw_factor": float(k),
                         "radius_km": float(k) * r,
                         "radius_2rmw_km": 2 * r, "radius_5rmw_km": 5 * r})


def _sample_rmw(times, obs, max_gap_hours):
    """Exact observations or linear interpolation between adjacent valid rows.

    Never extrapolate, cross an explicit missing value, or cross a long gap.
    """
    if not np.isfinite(max_gap_hours) or max_gap_hours <= 0:
        raise ValueError("max_rmw_gap_hours must be finite and positive")
    t = _utc_naive(times)
    obs = obs.sort_values("time").reset_index(drop=True)
    s = _utc_naive(obs.time)
    if s.has_duplicates or len(s) == 0:
        raise ValueError("RMW observations must have unique times and must not be empty")
    values = medicane_radius(obs.rmw_km).rmw_km.to_numpy()
    result = pd.DataFrame({"rmw_km": np.nan, "rmw_method": "missing",
                           "rmw_time_left": pd.NaT, "rmw_time_right": pd.NaT},
                          index=np.arange(len(t)))
    # Time differences are calculated in seconds from a nearby origin to
    # avoid dependence on pandas' datetime resolution (ns/us).
    x = (t - s[0]).total_seconds().to_numpy()
    xp = (s - s[0]).total_seconds().to_numpy()
    right = np.searchsorted(xp, x)
    for i, j in enumerate(right):
        if j < len(s) and x[i] == xp[j] and np.isfinite(values[j]):
            result.loc[i] = [values[j], "observed", s[j], s[j]]
        elif 0 < j < len(s):
            gap = xp[j] - xp[j - 1]
            if gap <= max_gap_hours * 3600 and np.isfinite(values[j - 1:j + 1]).all():
                fraction = (x[i] - xp[j - 1]) / gap
                result.loc[i] = [values[j - 1] + fraction * (values[j] - values[j - 1]),
                                 "interpolated", s[j - 1], s[j]]
    return result


def attach_sebastianelli_rmw(track, storm, *, time_col="time", phase="all",
                            max_rmw_gap_hours=36.0, rmw_factor=3.0):
    """Attach event-specific observed/interpolated RMW to all track rows.

    Preserves row order/index; missing values remain visible. No extrapolation.
    36 h is a configurable interpolation policy, NOT a limit from the paper.
    The full sequence is used before phase filtering, so an excluded phase
    breaks interpolation rather than being silently bridged.
    """
    obs = load_sebastianelli_rmw(storm)
    selected = load_sebastianelli_rmw(storm, phase)
    obs.loc[~obs.time.isin(selected.time), "rmw_km"] = np.nan
    out = track.copy()
    sampled = _sample_rmw(out[time_col], obs, max_rmw_gap_hours)
    for col in sampled:
        out[col] = sampled[col].to_numpy()
    out["rmw_source"] = RMW_SOURCE
    out["rmw_storm"] = obs.storm.iloc[0]
    out["rmw_phase_filter"] = phase
    for col, values in medicane_radius(out.rmw_km, rmw_factor).items():
        out[col] = values.to_numpy()
    # Vmax is not needed for the radius. Preserve a supplied wind column;
    # otherwise expose only exact ASCAT observations, never a pressure proxy.
    if "vmax_ms" not in out:
        exact_wind = obs.set_index("time").vmax_ms
        out["vmax_ms"] = exact_wind.reindex(_utc_naive(out[time_col])).to_numpy()
    return out


def prepare_track(track, *, storm=None, rmw_phase="all", max_rmw_gap_hours=36.0,
                  rmw_factor=3.0, missing_rmw="drop", interp_minutes=None,
                  time_col="time", lat_col="lat", lon_col="lon", pres_col="pressure"):
    """Internal preparation shared by thinning and unthinned matchup.

    Supply either an rmw_km column or storm=<Table 2 event>. No fallback
    pressure regression. Any existing radius is recomputed from RMW and k.
    """
    tr = track.copy().rename(columns={time_col: "time", lat_col: "lat", lon_col: "lon",
                                      pres_col: "pressure"})
    if not tr.columns.is_unique or not {"time", "lat", "lon"}.issubset(tr):
        raise ValueError("Provide unambiguous time, lat, lon columns")
    if len(tr) == 0:
        raise ValueError("Track must not be empty")
    tr["time"] = _utc_naive(tr.time)
    tr = tr.sort_values("time").reset_index(drop=True)
    if tr.time.duplicated().any():
        raise ValueError("Track times must be unique (one storm per call)")
    if "rmw_storm" in tr and tr.rmw_storm.nunique() > 1:
        raise ValueError("Use one storm per call")
    if not np.isfinite(tr[["lat", "lon"]].to_numpy(dtype=float)).all() or (tr.lat.abs() > 90).any():
        raise ValueError("Track coordinates must be finite and latitude within [-90,90]")
    if "pressure" not in tr:
        tr["pressure"] = np.nan
    if storm is not None and "rmw_km" in tr:
        raise ValueError("Choose storm=... OR an existing rmw_km column, not both")
    if storm is None and "rmw_km" not in tr:
        raise ValueError("Provide rmw_km or storm='Ianos' (no pressure-derived fallback)")
    if missing_rmw not in ("drop", "raise"):
        raise ValueError("missing_rmw must be drop or raise")
    if interp_minutes is not None and (not np.isfinite(interp_minutes) or interp_minutes <= 0):
        raise ValueError("interp_minutes must be finite and positive")
    tr["is_interpolated"] = False
    step = tr.time.diff().median() / pd.Timedelta(minutes=1) if len(tr) > 1 else 0
    if interp_minutes is not None and step > interp_minutes * 1.01:
        original = tr.copy()
        idx = pd.DatetimeIndex(tr.time).union(pd.date_range(tr.time.iloc[0], tr.time.iloc[-1],
                                                         freq=pd.Timedelta(minutes=interp_minutes)))
        tr = tr.set_index("time").reindex(idx)
        for col in ["lat", "lon", "pressure"]:
            tr[col] = tr[col].interpolate(method="time", limit_area="inside")
        tr = tr.rename_axis("time").reset_index()
        added = ~tr.time.isin(original.time)
        tr["is_interpolated"] = added
        if storm is None:
            sampled = _sample_rmw(tr.time, original, max_rmw_gap_hours)
            # Only fill newly introduced times; preserve original provenance/NaNs.
            for col in sampled:
                if col not in tr:
                    tr[col] = pd.NaT if col.startswith("rmw_time_") else (
                        "provided" if col == "rmw_method" else np.nan)
                tr.loc[added, col] = sampled.loc[added, col].to_numpy()
            if "rmw_source" not in tr:
                tr["rmw_source"] = "user supplied RMW"
            sources = original.get("rmw_source", pd.Series(["user supplied RMW"])).dropna().unique()
            tr.loc[added, "rmw_source"] = sources[0] if len(sources) == 1 else "interpolation of supplied RMW"
    if storm is not None:
        tr = attach_sebastianelli_rmw(tr, storm, phase=rmw_phase,
                                     max_rmw_gap_hours=max_rmw_gap_hours, rmw_factor=rmw_factor)
    else:
        for col, values in medicane_radius(tr.rmw_km, rmw_factor).items():
            tr[col] = values.to_numpy()
        if "rmw_source" not in tr:
            tr["rmw_source"] = "user supplied RMW"
        if "rmw_method" not in tr:
            tr["rmw_method"] = np.where(tr.rmw_km.notna(), "provided", "missing")
        for col in ("rmw_time_left", "rmw_time_right"):
            if col not in tr:
                tr[col] = pd.NaT
    if "vmax_ms" not in tr:
        tr["vmax_ms"] = np.nan
    missing = tr.rmw_km.isna()
    if missing.any():
        msg = f"{missing.sum()}/{len(tr)} track points have no supported RMW; no extrapolation is applied."
        if missing_rmw == "raise" or missing.all():
            raise ValueError(msg)
        warnings.warn(msg + " Dropping these points.", UserWarning, stacklevel=2)
        tr = tr.loc[~missing].copy()
    return tr.reset_index(drop=True)
