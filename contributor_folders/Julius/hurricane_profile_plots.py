"""
hurricane_profile_plots.py
==========================

Plots for the output of `track_grid_matchup()` (hurricane_track_matchup.py).

Functions
---------
summarize_profiles()     : mean +/- SD per variable x lag day x depth
plot_profiles_by_day()   : vertical profiles (one panel per variable), one line
                           per day relative to passage, shaded +/- SD
plot_track_sections()    : depth x along-track sections for selected days
                           (absolute values or anomaly vs. pre-storm baseline),
                           with a pressure / radius strip on top
plot_along_track()       : value at one depth (or a surface 2-D variable)
                           along the track, one line per day, shaded +/- SD

SD options (`spread`)
---------------------
"track"  : SD across track points of the circle means  (how much the
           response varies along the track)
"circle" : pooled within-circle spatial SD (sqrt of mean variance)  (how
           heterogeneous the field is inside the circles)
For variables averaged in log10 space (std_is_log10 = True, e.g. Chl-a),
statistics are computed in log10 and back-transformed, so bands are
asymmetric: 10**(mean_log +/- sd_log).

Requirements: numpy, pandas, matplotlib
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import matplotlib.colors as mcolors
import matplotlib.dates as mdates
from matplotlib.cm import ScalarMappable

DEFAULT_LABELS = {
    "chl": "Chl-a (mg m$^{-3}$)", "chla": "Chl-a (mg m$^{-3}$)",
    "temp": "Temperature (°C)", "thetao": "Temperature (°C)", "sst": "SST (°C)",
    "sal": "Salinity", "so": "Salinity", "sss": "SSS",
}


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _label(v, labels):
    return (labels or {}).get(v, DEFAULT_LABELS.get(v, v))


def _lag_colors(lags):
    """Diverging by day: pre-storm = blues, passage (0) = black, post = reds."""
    lags = sorted(lags)
    neg = [l for l in lags if l < 0]
    pos = [l for l in lags if l > 0]
    cols = {}
    for i, l in enumerate(neg):          # far past = light, just before = dark
        cols[l] = plt.cm.Blues(0.35 + 0.6 * (i + 1) / max(len(neg), 1))
    for i, l in enumerate(pos):          # just after = light, far after = dark
        cols[l] = plt.cm.Reds(0.35 + 0.6 * (i + 1) / max(len(pos), 1))
    if 0 in lags:
        cols[0] = (0.1, 0.1, 0.1, 1.0)
    return cols


def _lag_cmap(lags):
    lags = sorted(lags)
    cols = _lag_colors(lags)
    cmap = mcolors.ListedColormap([cols[l] for l in lags])
    bounds = np.arange(len(lags) + 1) - 0.5
    return cmap, mcolors.BoundaryNorm(bounds, cmap.N)


def _select(profiles, variables=None, lags=None, point_ids=None, time_range=None):
    d = profiles
    if variables is not None:
        d = d[d["variable"].isin(variables)]
    if lags is not None:
        d = d[d["lag_day"].isin(list(lags))]
    if point_ids is not None:
        d = d[d["point_id"].isin(list(point_ids))]
    if time_range is not None:
        t0, t1 = pd.to_datetime(time_range[0]), pd.to_datetime(time_range[1])
        d = d[(d["time"] >= t0) & (d["time"] <= t1)]
    return d


def _add_anomaly(d, baseline_lags):
    """Subtract, for each point/variable/depth, the mean over baseline lags
    (log10 ratio for log variables -> anomaly expressed as log10(x / x_pre))."""
    d = d.copy()
    is_log = d["std_is_log10"].astype(bool)
    d["_val"] = np.where(is_log, np.log10(d["mean"].where(d["mean"] > 0)), d["mean"])
    key = ["point_id", "variable", "depth_key"]
    d["depth_key"] = d["depth"].fillna(-999)
    base = (d[d["lag_day"].isin(list(baseline_lags))]
            .groupby(key)["_val"].mean().rename("_base"))
    d = d.join(base, on=key)
    d["anom"] = d["_val"] - d["_base"]
    return d.drop(columns=["_val", "_base", "depth_key"])


# ---------------------------------------------------------------------------
# 1. Summary table
# ---------------------------------------------------------------------------
def summarize_profiles(profiles, variables=None, lags=None, point_ids=None,
                       time_range=None, spread="track", anomaly=False,
                       baseline_lags=(-3, -2, -1)):
    """
    Collapse the track dimension: one row per variable x lag_day x depth with
    center, lo, hi (center +/- 1 SD, back-transformed for log variables),
    plus n_points.

    anomaly=True -> values are differences from the pre-storm baseline
    (mean of `baseline_lags`); for log variables the anomaly is log10(x/x_pre).
    """
    # baseline needs the pre-storm days -> compute anomalies BEFORE filtering lags
    d = _select(profiles, variables, None, point_ids, time_range)
    if anomaly:
        missing = set(baseline_lags) - set(d["lag_day"].unique())
        if missing:
            raise ValueError(f"baseline lags {sorted(missing)} not in the matchup output")
        d = _add_anomaly(d, baseline_lags)
    if lags is not None:
        d = d[d["lag_day"].isin(list(lags))]
    d = d.assign(depth_key=d["depth"].fillna(-999))
    out = []
    for (v, lag, dk), g in d.groupby(["variable", "lag_day", "depth_key"]):
        is_log = bool(g["std_is_log10"].iloc[0])
        if anomaly:
            x = g["anom"].to_numpy()
            c, s = np.nanmean(x), np.nanstd(x, ddof=1) if np.isfinite(x).sum() > 1 else np.nan
            lo, hi = c - s, c + s
        else:
            x = np.log10(g["mean"].where(g["mean"] > 0)) if is_log else g["mean"]
            c = np.nanmean(x)
            if spread == "track":
                s = np.nanstd(x, ddof=1) if np.isfinite(x).sum() > 1 else np.nan
            elif spread == "circle":
                s = np.sqrt(np.nanmean(g["std"].to_numpy() ** 2))
            else:
                raise ValueError("spread must be 'track' or 'circle'")
            lo, hi = c - s, c + s
            if is_log:
                c, lo, hi = 10 ** c, 10 ** lo, 10 ** hi
        out.append({"variable": v, "lag_day": lag,
                    "depth": np.nan if dk == -999 else dk,
                    "center": c, "lo": lo, "hi": hi, "n_points": g["point_id"].nunique(),
                    "is_log": is_log, "anomaly": anomaly})
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# 2. Vertical profiles by day
# ---------------------------------------------------------------------------
def plot_profiles_by_day(profiles, variables=None, lags=None, point_ids=None,
                         time_range=None, spread="track", anomaly=False,
                         baseline_lags=(-3, -2, -1), show_sd_for=(0,),
                         log_x_for_log_vars=True, labels=None, max_depth=None,
                         ncols=None, panel_size=(3.2, 4.6), title=None):
    """
    One panel per variable: x = value, y = depth (downwards). One line per day
    relative to the storm passage; +/- 1 SD shaded for the days in `show_sd_for`
    (default: day 0 only, to keep panels readable; use show_sd_for="all").
    Variables without depth (e.g. a surface SST) are shown as mean +/- SD vs day.

    Returns (fig, summary_df).
    """
    summ = summarize_profiles(profiles, variables, lags, point_ids, time_range,
                              spread, anomaly, baseline_lags)
    variables = variables or list(dict.fromkeys(summ["variable"]))
    all_lags = sorted(summ["lag_day"].unique())
    cols = _lag_colors(all_lags)
    sd_lags = all_lags if show_sd_for == "all" else list(show_sd_for or [])

    n = len(variables)
    ncols = ncols or min(n, 4)
    nrows = int(np.ceil(n / ncols))
    fig, axes = plt.subplots(nrows, ncols, figsize=(panel_size[0] * ncols, panel_size[1] * nrows),
                             squeeze=False, constrained_layout=True)

    for ax, v in zip(axes.flat, variables):
        s = summ[summ["variable"] == v]
        is_log = bool(s["is_log"].iloc[0])
        has_depth = s["depth"].notna().any()
        xlabel = _label(v, labels)
        if anomaly:
            xlabel = (f"log$_{{10}}$({v} / pre-storm)" if is_log else f"Δ {xlabel}")

        if has_depth:
            if max_depth is not None:
                s = s[s["depth"] <= max_depth]
            for lag in all_lags:
                g = s[s["lag_day"] == lag].sort_values("depth")
                if g.empty:
                    continue
                if lag in sd_lags:
                    ax.fill_betweenx(g["depth"], g["lo"], g["hi"], color=cols[lag],
                                     alpha=0.18, lw=0)
                ax.plot(g["center"], g["depth"], color=cols[lag],
                        lw=2.4 if lag == 0 else 1.4, zorder=3 if lag == 0 else 2)
            ax.invert_yaxis()
            ax.set_ylabel("Depth (m)")
            ax.set_xlabel(xlabel)
            if anomaly:
                ax.axvline(0, color="0.6", lw=0.8, zorder=1)
            elif is_log and log_x_for_log_vars:
                ax.set_xscale("log")
        else:  # 2-D variable: mean +/- SD vs day
            g = s.sort_values("lag_day")
            ax.fill_between(g["lag_day"], g["lo"], g["hi"], color="0.5", alpha=0.2, lw=0)
            ax.plot(g["lag_day"], g["center"], color="0.15", lw=1.6)
            ax.scatter(g["lag_day"], g["center"], c=[cols[l] for l in g["lag_day"]],
                       s=36, zorder=3, edgecolor="white", linewidth=1)
            ax.axvline(0, color="0.6", lw=0.8, ls="--")
            ax.xaxis.set_major_locator(plt.MaxNLocator(integer=True))
            ax.set_xlabel("Days from passage")
            ax.set_ylabel(xlabel)
            if anomaly:
                ax.axhline(0, color="0.6", lw=0.8)
            elif is_log and log_x_for_log_vars:
                ax.set_yscale("log")
        ax.set_title(v, loc="left", fontsize=11, fontweight="bold")
        ax.grid(True, color="0.9", lw=0.6)
        for sp in ("top", "right"):
            ax.spines[sp].set_visible(False)

    for ax in axes.flat[n:]:
        ax.set_visible(False)

    cmap, norm = _lag_cmap(all_lags)
    cb = fig.colorbar(ScalarMappable(norm=norm, cmap=cmap), ax=axes, shrink=0.8,
                      ticks=np.arange(len(all_lags)), pad=0.02)
    cb.ax.set_yticklabels([f"{l:+d}" if l else "0 (passage)" for l in all_lags])
    cb.set_label("Days relative to storm passage")

    sd_txt = {"track": "SD across track points", "circle": "pooled within-circle SD"}[spread]
    if anomaly:
        sd_txt = "SD across track points"
    npts = summ["n_points"].max()
    fig.suptitle(title or f"Mean profiles along the track (n = {npts} points); "
                 f"shading = ±1 {sd_txt}", fontsize=11)
    return fig, summ


# ---------------------------------------------------------------------------
# 3. Depth x along-track sections
# ---------------------------------------------------------------------------
def plot_track_sections(profiles, variable, lags=(-1, 0, 3, 7), anomaly=True,
                        baseline_lags=(-3, -2, -1), max_depth=None, labels=None,
                        cmap=None, vlim=None, figsize=None, title=None):
    """
    Depth x along-track sections of `variable` for selected days relative to
    passage. Top strip: central pressure and circle radius (two separate axes,
    no dual y-axis). With anomaly=True each section shows the change from the
    pre-storm baseline (diverging colormap centred on 0).
    """
    d = profiles[(profiles["variable"] == variable) & profiles["depth"].notna()]
    if d.empty:
        raise ValueError(f"{variable!r} has no depth dimension; use plot_along_track().")
    if max_depth is not None:
        d = d[d["depth"] <= max_depth]
    is_log = bool(d["std_is_log10"].iloc[0])
    if anomaly:
        d = _add_anomaly(d, baseline_lags)
        val = "anom"
    else:
        val = "mean"

    track = d.drop_duplicates("point_id").sort_values("point_id")
    times = pd.to_datetime(track["time"]).to_numpy()
    depths = np.sort(d["depth"].unique())

    grids = {}
    for lag in lags:
        g = d[d["lag_day"] == lag].pivot_table(index="depth", columns="point_id", values=val)
        grids[lag] = g.reindex(index=depths, columns=track["point_id"]).to_numpy()

    stack = np.concatenate([g.ravel() for g in grids.values()])
    stack = stack[np.isfinite(stack)]
    if anomaly:
        lim = vlim or np.nanpercentile(np.abs(stack), 98)
        norm = mcolors.TwoSlopeNorm(vcenter=0, vmin=-lim, vmax=lim)
        cmap = cmap or "RdBu_r"
        clabel = (f"log$_{{10}}$({variable} / pre-storm)" if is_log
                  else f"Δ {_label(variable, labels)} vs pre-storm")
    else:
        lo, hi = vlim or (np.nanpercentile(stack, 2), np.nanpercentile(stack, 98))
        norm = mcolors.LogNorm(lo, hi) if is_log else mcolors.Normalize(lo, hi)
        cmap = cmap or ("YlGnBu" if is_log else "viridis")
        clabel = _label(variable, labels)

    n = len(lags)
    figsize = figsize or (10, 1.6 + 2.2 * n)
    fig, axes = plt.subplots(n + 2, 1, figsize=figsize, sharex=True, constrained_layout=True,
                             gridspec_kw={"height_ratios": [0.7, 0.7] + [2] * n})
    axp, axr = axes[0], axes[1]
    axp.plot(times, track["pressure"], color="0.15", lw=1.5)
    axp.set_ylabel("p (hPa)")
    axp.invert_yaxis()                      # stronger storm plots higher
    axr.plot(times, track["radius_km"], color="0.15", lw=1.5)
    axr.set_ylabel("Radius (km)")
    for a in (axp, axr):
        a.grid(True, color="0.9", lw=0.6)
        for sp in ("top", "right"):
            a.spines[sp].set_visible(False)

    for ax, lag in zip(axes[2:], lags):
        pm = ax.pcolormesh(times, depths, grids[lag], cmap=cmap, norm=norm, shading="nearest")
        ax.invert_yaxis()
        ax.set_ylabel("Depth (m)")
        ax.set_title(f"Day {lag:+d}" if lag else "Day 0 (passage)", loc="left", fontsize=10)
    axes[-1].xaxis.set_major_formatter(mdates.ConciseDateFormatter(axes[-1].xaxis.get_major_locator()))
    axes[-1].set_xlabel("Track time (UTC)")
    fig.colorbar(pm, ax=axes[2:], shrink=0.9, pad=0.01, label=clabel)
    fig.suptitle(title or f"{variable}: depth sections along the track"
                 + (" (anomaly vs. days " + ", ".join(f"{b:+d}" for b in baseline_lags) + ")"
                    if anomaly else ""), fontsize=11)
    return fig


# ---------------------------------------------------------------------------
# 4. Values along the track at one depth (or surface 2-D variables)
# ---------------------------------------------------------------------------
def plot_along_track(profiles, variables=None, depth=None, lags=(-1, 0, 3, 7),
                     anomaly=False, baseline_lags=(-3, -2, -1), labels=None,
                     show_sd=True, figsize=None, title=None):
    """
    One panel per variable: value along the track (x = track time) at `depth`
    (nearest level; None = shallowest level, or the 2-D field), one line per
    day relative to passage, shaded +/- within-circle SD. Pressure strip on top.
    """
    d = profiles if variables is None else profiles[profiles["variable"].isin(variables)]
    variables = variables or list(dict.fromkeys(d["variable"]))
    cols = _lag_colors(lags)
    n = len(variables)
    figsize = figsize or (10, 1.4 + 2.4 * n)
    fig, axes = plt.subplots(n + 1, 1, figsize=figsize, sharex=True, constrained_layout=True,
                             gridspec_kw={"height_ratios": [0.7] + [2] * n})

    track = d.drop_duplicates("point_id").sort_values("point_id")
    axes[0].plot(pd.to_datetime(track["time"]), track["pressure"], color="0.15", lw=1.5)
    axes[0].set_ylabel("p (hPa)")
    axes[0].invert_yaxis()

    for ax, v in zip(axes[1:], variables):
        g = d[d["variable"] == v]
        is_log = bool(g["std_is_log10"].iloc[0])
        if g["depth"].notna().any():
            levels = np.sort(g["depth"].dropna().unique())
            z = levels[0] if depth is None else levels[np.argmin(np.abs(levels - depth))]
            g = g[g["depth"] == z]
            ztxt = f" at {z:g} m"
        else:
            ztxt = ""
        if anomaly:
            g = _add_anomaly(g, baseline_lags)
        for lag in lags:
            h = g[g["lag_day"] == lag].sort_values("time")
            if h.empty:
                continue
            t = pd.to_datetime(h["time"])
            if anomaly:
                y = h["anom"]
            else:
                y = h["mean"]
                if show_sd:
                    if is_log:
                        lo, hi = 10 ** (np.log10(y) - h["std"]), 10 ** (np.log10(y) + h["std"])
                    else:
                        lo, hi = y - h["std"], y + h["std"]
                    ax.fill_between(t, lo, hi, color=cols[lag], alpha=0.15, lw=0)
            ax.plot(t, y, color=cols[lag], lw=2.2 if lag == 0 else 1.4,
                    label=f"Day {lag:+d}" if lag else "Day 0")
        lab = _label(v, labels)
        ax.set_ylabel((f"log$_{{10}}$(x/pre)" if is_log else f"Δ {lab}") if anomaly else lab)
        if anomaly:
            ax.axhline(0, color="0.6", lw=0.8)
        elif is_log:
            ax.set_yscale("log")
        ax.set_title(f"{v}{ztxt}", loc="left", fontsize=10, fontweight="bold")

    for a in axes:
        a.grid(True, color="0.9", lw=0.6)
        for sp in ("top", "right"):
            a.spines[sp].set_visible(False)
    axes[1].legend(ncol=len(lags), fontsize=8, frameon=False, loc="upper left",
                   bbox_to_anchor=(0, 1.25))
    axes[-1].xaxis.set_major_formatter(mdates.ConciseDateFormatter(axes[-1].xaxis.get_major_locator()))
    axes[-1].set_xlabel("Track time (UTC)")
    fig.suptitle(title or ("Along-track values" + ("" if anomaly else "; shading = ±1 within-circle SD")),
                 fontsize=11)
    return fig


# ---------------------------------------------------------------------------
# Example
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    import xarray as xr
    from hurricane_track_matchup import track_grid_matchup

    rng = np.random.default_rng(2)
    t = pd.date_range("2024-09-01", periods=72, freq="h")
    track = pd.DataFrame({"time": t, "lat": np.linspace(20, 26, 72),
                          "lon": np.linspace(-70, -78, 72),
                          "pressure": np.r_[np.linspace(1000, 935, 45), np.linspace(935, 975, 27)]})
    days = pd.date_range("2024-08-26", "2024-09-15")
    lat, lon = np.arange(16, 30, 0.05), np.arange(-82, -66, 0.05)
    depth = np.array([3, 5, 10, 15, 20, 30, 40, 50, 60, 75, 90, 100, 125, 150], float)
    T, Z, Y, X = np.meshgrid(np.arange(len(days)), depth, lat, lon, indexing="ij")
    # storm effect: after passage (day index >= 6) cooling in upper 50 m, Chl rise
    after = np.clip((T - 6) / 3, 0, 1) * np.exp(-((T - 6) / 10) ** 2 * (T > 6))
    near = np.exp(-(((Y - 23) / 3) ** 2 + ((X + 74) / 4) ** 2))
    temp = 29 - 0.08 * Z - 2.5 * after * near * np.exp(-Z / 40) + rng.normal(0, 0.15, T.shape)
    chl = np.exp(np.log(0.05) + 1.2 * np.exp(-((Z - 90) / 25) ** 2)
                 + 0.8 * after * near * np.exp(-Z / 50) + rng.normal(0, 0.1, T.shape))
    sal = 36.4 + 0.003 * Z + 0.15 * after * near * np.exp(-Z / 40) + rng.normal(0, 0.02, T.shape)
    sst = temp[:, 0]
    co = {"time": days, "depth": depth, "lat": lat, "lon": lon}
    dims = ("time", "depth", "lat", "lon")
    data = {"temp": xr.DataArray(temp.astype("f4"), co, dims),
            "chl": xr.DataArray(chl.astype("f4"), co, dims),
            "sal": xr.DataArray(sal.astype("f4"), co, dims),
            "sst": xr.DataArray(sst.astype("f4"), {"time": days, "lat": lat, "lon": lon},
                                ("time", "lat", "lon"))}

    profiles, layers = track_grid_matchup(track, data, lags_days=range(-3, 8),
                                          radius_kwargs=dict(r_min=50, r_max=250),
                                          log_vars=("chl",))

    fig, summ = plot_profiles_by_day(profiles, variables=["temp", "chl", "sal", "sst"])
    fig.savefig("profiles_by_day.png", dpi=150)
    fig, _ = plot_profiles_by_day(profiles, variables=["temp", "chl", "sal", "sst"], anomaly=True,
                                  show_sd_for="all", lags=[-1, 0, 1, 3, 5, 7])
    fig.savefig("profiles_anomaly.png", dpi=150)
    plot_track_sections(profiles, "chl", lags=(0, 3, 7), anomaly=True).savefig("section_chl_anom.png", dpi=150)
    plot_track_sections(profiles, "temp", lags=(0, 3), anomaly=False).savefig("section_temp.png", dpi=150)
    plot_along_track(profiles, ["sst", "chl"], depth=3).savefig("along_track.png", dpi=150)
    print(summ.head())
