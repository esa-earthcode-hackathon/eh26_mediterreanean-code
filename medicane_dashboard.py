"""
medicane_dashboard.py - interactive explorer of the ocean response to a Medicane
==============================================================================

Reads ONLY the small products written by Section 1.4 of the notebook
(`*_alongtrack_profiles.nc`, `*_level_maps.nc`, `*_track_clean.csv`, `med_water_mask.nc`),
loads them into memory once and slices them on every interaction - the remote datacube is never
touched, so the widgets respond immediately.

Use it
  * inline in Jupyter:   import panel as pn; pn.extension()
                         from medicane_dashboard import build_dashboard
                         build_dashboard("outputs/ianos")
  * as a web app:        panel serve medicane_dashboard.py --show --args outputs/ianos

Layout (follows the hackathon draft)
  left : overview map + 4DMED-date / track-time players + variable selection
         level plots: maps of each selected variable at three selectable depths
  right: averaging box (1 / 9 / 25 px) and selected pixel;
         along-track sections for the selected date, time evolution of the selected pixel
         (click on a section to pick a pixel), along-track sections at passage
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
import holoviews as hv
import panel as pn
import matplotlib.colors as mcolors
import matplotlib.pyplot as plt

try:
    import cmocean.cm as cmo
except ImportError:
    cmo = None

hv.extension("bokeh", logo=False)

LAND = "#cfcfcf"
STORM = "#ff00ff"      # storm position / passage
PIXEL = "#17becf"      # selected pixel (cyan, as in the draft)
TRACK = "#d62728"

# label in the UI -> (variable name, colormap name, matplotlib fallback, log scale)
VARIABLES = {
    "Chlorophyll-a": ("chlorophyll", "algae", "Greens", True),
    "Temperature": ("temperature", "thermal", "inferno", False),
    "Salinity": ("salinity", "haline", "viridis", False),
    "Density": ("density", "dense", "Blues", False),
    "Velocities": ("speed_geo", "speed", "YlGnBu", False),
}
UNITS = {"chlorophyll": "mg m⁻³", "temperature": "°C", "salinity": "PSU", "density": "kg m⁻³", "speed_geo": "m s⁻¹"}


def _palette(name, fallback, n=256):
    cmap = getattr(cmo, name) if cmo is not None else plt.get_cmap(fallback)
    return [mcolors.to_hex(c) for c in cmap(np.linspace(0, 1, n))]


def _find(output_dir: Path, pattern: str) -> Path:
    hits = sorted(output_dir.glob(pattern))
    if not hits:
        raise FileNotFoundError(f"{pattern} not found in {output_dir} - run Section 1 of the notebook first")
    return hits[0]


def load_products(output_dir):
    """Load the notebook outputs into memory (a few tens of MB)."""
    output_dir = Path(output_dir)
    along = xr.open_dataset(_find(output_dir, "*_alongtrack_profiles.nc")).load()
    maps = xr.open_dataset(_find(output_dir, "*_level_maps.nc")).load()
    if {"u_geo", "v_geo"} <= set(maps) and "speed_geo" not in maps:
        maps["speed_geo"] = np.hypot(maps.u_geo, maps.v_geo)
    track = pd.read_csv(_find(output_dir, "*_track_clean.csv"), parse_dates=["time"])
    mask_file = output_dir / "med_water_mask.nc"
    mask = xr.open_dataset(mask_file).water_mask.load() if mask_file.exists() else None
    return along, maps, track, mask


def _limits(along, var, log):
    v = along[var].sel(box=along.box.values[0]).values
    v = v[np.isfinite(v)]
    if v.size == 0:
        return (0, 1)
    if log:
        v = v[v > 0]
        return tuple(np.nanpercentile(v, [2, 99.5]))
    return tuple(np.nanpercentile(v, [2, 98]))


def build_dashboard(output_dir, title=None):
    along, maps, track, mask = load_products(output_dir)
    storm = along.attrs.get("title", "Medicane").split(":")[0].replace("Medicane ", "")
    synthetic = bool(int(along.attrs.get("synthetic_test_data", 0)))
    title = title or f"Medicane {storm} - ocean response explorer (ESA 4DMED-Sea)"
    if synthetic:
        title += "  [SYNTHETIC TEST DATA - not real]"

    days = pd.DatetimeIndex(along.time.values)
    day_labels = [d.strftime("%Y-%m-%d") for d in days]
    dist = along.distance_km.values
    passage_time = pd.DatetimeIndex(along.passage_time.values)
    passage_day = pd.DatetimeIndex(along.passage_day.values)
    depths_map = [float(d) for d in maps.depth.values] if "depth" in maps.dims else []
    track_hourly = track.set_index("time").resample("1h").first().dropna().reset_index()
    track_labels = [t.strftime("%Y-%m-%d %H:%M") for t in track_hourly.time]
    available = {k: v for k, v in VARIABLES.items() if v[0] in along}
    styles = {k: dict(cmap=_palette(c, f), logz=log, clim=_limits(along, var, log))
              for k, (var, c, f, log) in available.items()}

    # ------------------------------------------------------------------ widgets
    t0 = track_labels[len(track_labels) // 2]
    d0 = pd.Timestamp(t0).strftime("%Y-%m-%d")
    date_w = pn.widgets.DiscretePlayer(name="4DMED date", options=day_labels,
                                       value=d0 if d0 in day_labels else day_labels[len(day_labels) // 2],
                                       interval=1500, loop_policy="loop", width=420)
    track_w = pn.widgets.DiscretePlayer(name="Track date-time (UTC)", options=track_labels,
                                        value=t0,
                                        interval=400, loop_policy="once", width=420)
    lock_w = pn.widgets.Checkbox(name="4DMED date follows the track", value=True)
    vars_w = pn.widgets.CheckBoxGroup(name="Variables", options=list(available),
                                      value=[v for v in ["Temperature", "Salinity"] if v in available], inline=False)
    defaults = [d for d in (3, 30, 100) if d in depths_map] or depths_map[:3]
    depth_ws = [pn.widgets.Select(name=f"Level {i + 1}", options={f"{d:g} m": d for d in depths_map},
                                  value=defaults[min(i, len(defaults) - 1)], width=110) for i in range(3)]
    box_npix = dict(zip(along.box.values.tolist(), along.box_npix.values.tolist()))
    box_w = pn.widgets.RadioButtonGroup(name="Averaging box", options={f"{n} pixel{'s' if n > 1 else ''}": k
                                                                       for k, n in box_npix.items()},
                                        value=int(along.box.values[0]), button_type="primary")
    ocean = np.flatnonzero(along.is_ocean.values.astype(bool))
    pixel_w = pn.widgets.IntSlider(name="Selected pixel (or click on a section)", start=0,
                                   end=along.sizes["pixel"] - 1, value=int(ocean[len(ocean) // 3]), width=420)

    def _sync(event):
        if lock_w.value:
            d = pd.Timestamp(event.new).strftime("%Y-%m-%d")
            if d in day_labels:
                date_w.value = d
    track_w.param.watch(_sync, "value")

    # ------------------------------------------------------------------ helpers
    def storm_state(track_time):
        t = pd.Timestamp(track_time)
        tt = track.time.values.astype("datetime64[ns]").astype("int64")      # unit-safe (pandas may parse to s/us)
        lon = np.interp(t.value, tt, track.lon)
        lat = np.interp(t.value, tt, track.lat)
        p = int(np.argmin(np.abs((passage_time - t).total_seconds())))
        return lon, lat, p

    def pixel_marker(p, kd=("lon", "lat")):
        return hv.Points([(float(along.lon[p]), float(along.lat[p]))], list(kd)).opts(
            color=PIXEL, size=11, line_color="black", marker="circle")

    def storm_marker(lon, lat, kd=("lon", "lat")):
        return hv.Points([(lon, lat)], list(kd)).opts(color="white", size=22, marker="cross", line_width=4) * \
            hv.Points([(lon, lat)], list(kd)).opts(color=TRACK, size=18, marker="cross", line_width=2)

    def set_pixel_from_x(x, y):
        if x is not None:
            pixel_w.value = int(np.argmin(np.abs(dist - x)))

    def set_pixel_from_lonlat(x, y):
        if x is not None and y is not None:
            pixel_w.value = int(np.argmin((along.lon.values - x) ** 2 + (along.lat.values - y) ** 2))

    # ------------------------------------------------------------------ overview
    # overview uses its own dimension names so Panel does not link its axes to the zoomed level maps
    OV = (hv.Dimension("ov_lon", label="lon (°E)"), hv.Dimension("ov_lat", label="lat (°N)"))

    def overview(track_time, pixel):
        lon, lat, _ = storm_state(track_time)
        if mask is not None:
            base = hv.Image((mask.lon.values, mask.lat.values, mask.values.astype(float)), list(OV)).opts(
                cmap=[LAND, "#dfeaf3"], clim=(0, 1), colorbar=False)
        else:
            base = hv.Points([], list(OV))
        x0, x1, y0, y1 = float(maps.lon.min()), float(maps.lon.max()), float(maps.lat.min()), float(maps.lat.max())
        box = hv.Bounds((x0, y0, x1, y1), kdims=list(OV)).opts(color="black", line_dash="dashed")
        path = hv.Path([np.c_[track.lon, track.lat]], list(OV)).opts(color=TRACK, line_width=2)
        return (base * box * path * storm_marker(lon, lat, OV) * pixel_marker(pixel, OV)).opts(
            width=470, height=230, title="Mediterranean Sea", toolbar=None,
            data_aspect=1 / np.cos(np.deg2rad(38)))

    # ------------------------------------------------------------------ level maps
    def level_maps(date, labels, d1, d2, d3, track_time, pixel):
        if not labels:
            return pn.pane.Markdown("Select at least one variable.")
        lon, lat, _ = storm_state(track_time)
        path = hv.Path([np.c_[track.lon, track.lat]]).opts(color=TRACK, line_width=2)
        panels = []
        for d in (d1, d2, d3):
            for lab in labels:
                var = available[lab][0]
                if var not in maps:
                    continue
                da = maps[var].sel(time=date, method="nearest")
                if "depth" in da.dims:
                    da = da.sel(depth=d, method="nearest")
                img = hv.Image((da.lon.values, da.lat.values, da.values), ["lon", "lat"], var).opts(
                    cmap=styles[lab]["cmap"], clim=styles[lab]["clim"], logz=styles[lab]["logz"], colorbar=True,
                    clipping_colors={"NaN": LAND}, tools=["hover", "tap"], width=330, height=250,
                    title=f"{lab} | {d:g} m | {date}", xlabel="lon", ylabel="lat", fontsize={"title": 9},
                    data_aspect=1 / np.cos(np.deg2rad(36)), frame_width=None)
                tap = hv.streams.Tap(source=img)
                tap.add_subscriber(set_pixel_from_lonlat)
                panels.append(img * path * storm_marker(lon, lat) * pixel_marker(pixel))
        return hv.Layout(panels).cols(len(labels)).opts(shared_axes=True)

    # ------------------------------------------------------------------ sections
    def _section(z2d, x, xlabel, lab, title, mld=None, dcm=None, xvals_dt=False):
        y = along.depth.values
        qm = hv.QuadMesh((x, y, z2d), [xlabel, "depth (m)"], available[lab][0]).opts(
            cmap=styles[lab]["cmap"], clim=styles[lab]["clim"], logz=styles[lab]["logz"], colorbar=True,
            clipping_colors={"NaN": LAND}, invert_yaxis=True, tools=["hover", "tap"],
            width=640, height=175, title=title, fontsize={"title": 9},
            colorbar_opts={"title": UNITS.get(available[lab][0], "")})
        tap = hv.streams.Tap(source=qm)
        if not xvals_dt:
            tap.add_subscriber(set_pixel_from_x)
        out = qm
        if mld is not None:
            out = out * hv.Curve((x, mld)).opts(color="white", line_width=1.5)
        if dcm is not None and lab == "Chlorophyll-a":
            out = out * hv.Curve((x, dcm)).opts(color="white", line_dash="dotted", line_width=1.5)
        return out

    def sections_for_date(date, labels, box, track_time, pixel):
        if not labels:
            return pn.pane.Markdown("Select at least one variable.")
        d = along.sel(time=date, box=box)
        _, _, p_storm = storm_state(track_time)
        on_day = np.flatnonzero(passage_day == pd.Timestamp(date))
        plots = []
        for lab in labels:
            var = available[lab][0]
            s = _section(d[var].transpose("depth", "pixel").values, dist, "distance along track (km)", lab,
                         f"{lab} | along-track section | {date}",
                         d.mld.values if "mld" in d else None, d.dcm_depth.values if "dcm_depth" in d else None)
            if on_day.size:   # pixels crossed by the storm centre on this day: dashed bracket
                s = s * hv.VLine(dist[on_day.min()]).opts(color=STORM, line_dash="dashed", line_width=1.5) * \
                    hv.VLine(dist[on_day.max()]).opts(color=STORM, line_dash="dashed", line_width=1.5)
            s = s * hv.VLine(dist[p_storm]).opts(color=STORM, line_width=2) * hv.VLine(dist[pixel]).opts(color=PIXEL, line_width=2)
            plots.append(s)
        return hv.Layout(plots).cols(1).opts(shared_axes=False)

    def pixel_evolution(pixel, labels, box, date):
        if not labels:
            return pn.pane.Markdown("")
        d = along.isel(pixel=pixel).sel(box=box)
        t = days + pd.Timedelta(hours=12)
        plots = []
        for lab in labels:
            var = available[lab][0]
            s = _section(d[var].transpose("depth", "time").values, t, "date", lab,
                         f"{lab} | pixel {pixel} ({float(d.lat):.2f}°N {float(d.lon):.2f}°E, {dist[pixel]:.0f} km) | passage "
                         f"{passage_time[pixel]:%d %b %H:%M}",
                         d.mld.values if "mld" in d else None, d.dcm_depth.values if "dcm_depth" in d else None,
                         xvals_dt=True)
            s = s * hv.VLine(passage_time[pixel]).opts(color=STORM, line_width=2, line_dash="dashed") * \
                hv.VLine(pd.Timestamp(date) + pd.Timedelta(hours=12)).opts(color="black", line_width=1)
            plots.append(s)
        return hv.Layout(plots).cols(1).opts(shared_axes=False)

    def sections_at_passage(labels, box, pixel):
        if not labels:
            return pn.pane.Markdown("")
        dk = along.sel(box=box)
        idx = days.get_indexer(passage_day)
        d = dk.isel(time=xr.DataArray(np.clip(idx, 0, None), dims="pixel")).where(xr.DataArray(idx >= 0, dims="pixel"))
        change = np.flatnonzero(np.diff(passage_day.values.astype("int64")) != 0) + 1
        plots = []
        for lab in labels:
            var = available[lab][0]
            s = _section(d[var].transpose("depth", "pixel").values, dist, "distance along track (km)", lab,
                         f"{lab} | each profile on its passage day",
                         d.mld.values if "mld" in d else None, d.dcm_depth.values if "dcm_depth" in d else None)
            for c in change:
                s = s * hv.VLine(0.5 * (dist[c - 1] + dist[c])).opts(color="black", line_dash="dotted", line_width=1)
                s = s * hv.Text(dist[c], float(along.depth[-1]) - 8, passage_day[c].strftime("%d %b")).opts(
                    text_font_size="8pt", text_align="left", text_color="white")
            s = s * hv.VLine(dist[pixel]).opts(color=PIXEL, line_width=2)
            plots.append(s)
        return hv.Layout(plots).cols(1).opts(shared_axes=False)

    # ------------------------------------------------------------------ layout
    bind = pn.bind
    ov = pn.panel(bind(overview, track_w, pixel_w))
    lv = pn.panel(bind(level_maps, date_w, vars_w, *depth_ws, track_w, pixel_w))
    s1 = pn.panel(bind(sections_for_date, date_w, vars_w, box_w, track_w, pixel_w))
    s2 = pn.panel(bind(pixel_evolution, pixel_w, vars_w, box_w, date_w))
    s3 = pn.panel(bind(sections_at_passage, vars_w, box_w, pixel_w))

    legend = pn.pane.HTML(
        f"<small><b style='color:{TRACK}'>✚</b> storm centre at the track time &nbsp; "
        f"<b style='color:{PIXEL}'>●</b> selected pixel &nbsp; <b style='color:{STORM}'>│</b> storm position (solid), pixels crossed that day (dashed), passage time &nbsp; "
        "white line = mixed-layer depth, dotted = chlorophyll maximum, grey = land/no data</small>")
    dashboard_card = pn.Card(
        pn.Row(ov, pn.Column(date_w, track_w, lock_w), pn.Column(pn.pane.Markdown("**Variables**"), vars_w)),
        legend, title="Dashboard", collapsible=False)
    levels_card = pn.Card(pn.Row(pn.Column(pn.pane.Markdown("**Depths**"), *depth_ws), lv),
                          title="Level plots", collapsible=True)
    sections_card = pn.Column(
        pn.Card(pn.Column(pn.pane.Markdown("**Profile averaging** - number of pixels around the track pixel "
                                           "averaged into each vertical profile"), box_w, pixel_w),
                title="Profile averaging parameters", collapsible=False),
        pn.Card(s1, title="Vertical sections along the track - selected 4DMED date", collapsible=True),
        pn.Card(s2, title="Time evolution of the selected pixel", collapsible=True),
        pn.Card(s3, title="Vertical sections along the track - each profile at its passage day", collapsible=True),
    )
    header = pn.pane.Markdown(f"## {title}", styles={"color": "#b00" if synthetic else "inherit"})
    return pn.Column(header, pn.Row(pn.Column(dashboard_card, levels_card), sections_card))


if __name__.startswith("bokeh"):          # `panel serve medicane_dashboard.py --args <output_dir>`
    pn.extension()
    _dir = sys.argv[1] if len(sys.argv) > 1 else "outputs/ianos"
    build_dashboard(_dir).servable(title="Medicane ocean response explorer")
