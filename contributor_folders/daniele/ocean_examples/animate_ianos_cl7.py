"""Full-crop temperature-anomaly movies with exclusive CL7/main track phases.

All writes are in ocean_examples. Uses original 4DMED levels and daily fields.
CL7 points inside the main track's time interval are omitted. No RMW overlays.
The historical rmw_bands helper remains available for the geometry diagnostic.
"""

import argparse
import csv
import hashlib
import json
import shutil
import subprocess

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as effects
from matplotlib.collections import LineCollection
import numpy as np
import pandas as pd
from PIL import Image
from pyproj import Geod
import shapely
from shapely.geometry import Polygon, mapping, shape

import xarray as xr
from download_and_plot import ROOT, save_json


DEPTHS = [1, 5, 10, 16, 22, 37]
EXTENT = [11.8, 25.8, 30.1, 41.3]
BASELINE = np.datetime64("2020-09-14T12:00", "ns")
SOURCE = "https://s3.waw4-1.cloudferro.com/EarthCODE/OSCAssets/ocean_datasets/tsgeo150.zarr/"
FPS, SECONDS, HOLD = 24, 18, 6
DELTA_LIMITS = (-3.5, 3.5)
BLACK_MARKER_SIZE, RED_MARKER_SIZE = 5, 6.5
CRS = ccrs.PlateCarree()
GEOD = Geod(ellps="WGS84")


def sha256(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read_tracks():
    main = pd.read_csv(ROOT.parent / "ianos.csv", parse_dates=["datetime_utc"])
    main["time"] = pd.to_datetime(main.datetime_utc, utc=True).dt.tz_localize(None)
    cl7 = pd.read_csv(ROOT.parent / "ianos_CL7_full_track.csv", parse_dates=["time"])
    cl7["time"] = pd.to_datetime(cl7.time, utc=True).dt.tz_localize(None)
    cl7 = cl7.rename(columns={"lon": "longitude", "lat": "latitude"})
    for track in [main, cl7]:
        if not track.time.is_monotonic_increasing or track.time.duplicated().any():
            raise ValueError("Track times must be unique and increasing")
    return main, cl7


def load_crop(cl7, offline):
    def field_at(t):
        value = np.datetime64(t, "D").astype("datetime64[ns]") + np.timedelta64(12, "h")
        return value if value <= np.datetime64(t, "ns") else value-np.timedelta64(1, "D")
    first, last = field_at(cl7.time.iloc[0]), field_at(cl7.time.iloc[-1])
    times = np.arange(first-np.timedelta64(1, "D"), last+np.timedelta64(1, "D"), np.timedelta64(1, "D"))
    path = ROOT / "data" / "ianos_temperature_cl7_crop.nc"
    if path.exists():
        with xr.open_dataset(path, engine="h5netcdf") as cached:
            if np.isin(times, cached.time.values).all():
                result = cached.sel(time=times, depth=DEPTHS).load()
                np.testing.assert_array_equal(result.time.values, times)
                return result
    if offline:
        raise FileNotFoundError("Full CL7 crop including previous day is required; run once without --offline")
    with xr.open_zarr(SOURCE, consolidated=True) as source:
        result = source[["to"]].sel(time=times, depth=DEPTHS,
                                    longitude=slice(*EXTENT[:2]), latitude=slice(*EXTENT[2:])).load(scheduler="single-threaded")
    for v in result.variables.values():
        v.encoding = {}
    result.attrs.update(source_url=SOURCE, subset_description="Full unchanged geographic crop; six exact levels; extra preceding day for first difference")
    path.parent.mkdir(parents=True, exist_ok=True)
    result.to_netcdf(path, engine="h5netcdf", encoding={"to": {"dtype": "float32", "zlib": True, "complevel": 4, "_FillValue": np.nan}})
    return result


def rmw_bands(main):
    source_path = ROOT.parent / "rmw_estimates" / "observed_radii.csv"
    obs = pd.read_csv(source_path, parse_dates=["time"])
    obs = obs.loc[obs.storm.str.casefold() == "ianos"].sort_values("time")
    if len(obs) < 2 or not np.isfinite(obs.rmw_km).all():
        raise ValueError("At least two valid RMW observations are required")
    anchor = obs.time.iloc[0]
    xp = (obs.time-anchor).dt.total_seconds().to_numpy()
    x = (main.time-anchor).dt.total_seconds().to_numpy()
    # np.interp explicitly holds the endpoint value beyond the observed interval.
    rmw = np.interp(x, xp, obs.rmw_km.to_numpy())
    method = np.where(x < xp[0], "held_first_observation", np.where(x > xp[-1], "held_last_observation", "interpolated"))
    method[np.isin(x, xp)] = "observed"
    if "rmw_km" in main:
        existing = main.rmw_km.notna().to_numpy()
        np.testing.assert_allclose(rmw[existing], main.rmw_km.to_numpy()[existing], atol=1e-6)
    output = main[["time", "longitude", "latitude"]].copy()
    output["rmw_km"] = rmw
    output["radius_2rmw_km"], output["radius_3rmw_km"] = 2*rmw, 3*rmw
    output["method"] = method
    output.to_csv(ROOT / "cl7_video_rmw_radii.csv", index=False)
    cache_path = ROOT / "ianos_rmw_footprints.geojson"
    signature = {"main_track_sha256": sha256(ROOT.parent / "ianos.csv"),
                 "observed_radii_sha256": sha256(source_path), "circle_vertices": 180,
                 "endpoint_policy": "hold_nearest_observed_value"}
    if cache_path.exists():
        saved = json.loads(cache_path.read_text(encoding="utf-8"))
        if saved.get("provenance") == signature:
            return [shape(f["geometry"]) for f in saved["features"]], output, obs, signature
    azimuth = np.linspace(0, 360, 180, endpoint=False)
    geometries = []
    for factor in [1, 2, 3]:
        discs = []
        for lon, lat, radius in zip(main.longitude, main.latitude, rmw):
            xring, yring, _ = GEOD.fwd(np.full(len(azimuth), lon), np.full(len(azimuth), lat), azimuth, np.full(len(azimuth), radius*factor*1000))
            discs.append(Polygon(np.column_stack([xring, yring])))
        union = shapely.union_all(discs)
        if not union.is_valid:
            raise ValueError("Invalid RMW footprint")
        geometries.append(union)
        print(f"Computed {factor} RMW band", flush=True)
    assert geometries[1].buffer(1e-9).covers(geometries[0])
    assert geometries[2].buffer(1e-9).covers(geometries[1])
    save_json(cache_path, {"type": "FeatureCollection", "provenance": signature,
                          "features": [{"type": "Feature", "properties": {"rmw_factor": factor}, "geometry": mapping(g)} for factor, g in zip([1, 2, 3], geometries)]})
    return geometries, output, obs, signature


def gapped_segments(track):
    """Never bridge CL7's 6h/13h gaps with invented positions."""
    if track.empty:
        return []
    values = track[["longitude", "latitude"]].to_numpy()
    breaks = np.flatnonzero(track.time.diff().gt(pd.Timedelta(minutes=90)).to_numpy())
    return [segment for segment in np.split(values, breaks) if len(segment)>1]


def visible_cl7(main, cl7):
    """Discard CL7 during the inclusive main-track interval, keeping both tails."""
    start, end = main.time.iloc[0], main.time.iloc[-1]
    return cl7.loc[(cl7.time < start) | (cl7.time > end)].copy()


def observation_frame_times(main, cl7):
    """Use actual active-track times, not arbitrary video sampling times.

    Uniform video targets select the latest preceding observation in the
    composite track. CL7 gaps hold its last observed timestamp/position;
    there are no invented hourly positions or intermediate clock minutes.
    Preserve the exact main-track boundary times at the two colour switches.
    """
    black_track = visible_cl7(main, cl7)
    candidates = np.sort(np.r_[main.time.to_numpy(dtype="datetime64[ns]"), black_track.time.to_numpy(dtype="datetime64[ns]")])
    assert np.all(np.diff(candidates)>np.timedelta64(0,"ns"))
    start, end = candidates[0], candidates[-1]
    count_motion = FPS*SECONDS-2*HOLD
    targets = start+(np.linspace(0,1,count_motion)*(end-start).astype("timedelta64[ns]").astype(np.int64)).astype("timedelta64[ns]")
    selected = candidates[np.searchsorted(candidates, targets, side="right")-1]
    first_main = main.time.iloc[0].to_datetime64().astype("datetime64[ns]")
    last_main = main.time.iloc[-1].to_datetime64().astype("datetime64[ns]")
    selected[np.searchsorted(targets,first_main)] = first_main
    selected[np.searchsorted(targets,last_main,side="right")-1] = last_main
    times = np.r_[np.repeat(start,HOLD), selected, np.repeat(end,HOLD)]
    assert np.all(np.diff(times)>=np.timedelta64(0,"ns"))
    assert np.isin(times,candidates).all()
    main_phase = (times>=first_main)&(times<=last_main)
    assert np.isin(times[main_phase],main.time.to_numpy(dtype="datetime64[ns]")).all()
    assert np.isin(times[~main_phase],black_track.time.to_numpy(dtype="datetime64[ns]")).all()
    return times


def make_figure(data, delta, mode, limits, main, cl7):
    fig, grid = plt.subplots(2, 3, figsize=(16, 9), dpi=120, subplot_kw={"projection": CRS})
    fig.subplots_adjust(left=.035, right=.975, top=.89, bottom=.045, hspace=.32, wspace=.10)
    fig.patch.set_facecolor("#f6f8fa")
    title = "Ianos | Temperature anomaly from previous day" if mode == "daily" else "Ianos | Temperature anomaly from 2020-09-14 12:00 UTC"
    fig.text(.055, .966, title, fontsize=18, weight="bold", color="#1c343f", va="top")
    clock_label = fig.text(.965, .962, "", fontsize=11, weight="normal",
                          color="#1c343f", ha="right", va="top", animated=True)
    meshes, artists = [], []
    for k, ax in enumerate(grid.flat):
        ax.set_extent(EXTENT, crs=CRS)
        ax.set_facecolor("#e8f0f5")
        mesh = ax.pcolormesh(data.longitude, data.latitude, delta.isel(time=0, depth=k), shading="auto", cmap="RdBu_r",
                             vmin=limits[0], vmax=limits[1], transform=CRS)
        meshes.append(mesh)
        ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor="#deded5", edgecolor="none", zorder=3)
        ax.coastlines("50m", linewidth=.5, color="#626a67", zorder=4)
        transform = CRS._as_mpl_transform(ax)
        ax.add_collection(LineCollection(gapped_segments(cl7), colors="black", linewidths=.7, alpha=.65, transform=transform, zorder=6))
        labels = ax.gridlines(draw_labels=True, linewidth=.3, alpha=.25, xlocs=[12,16,20,24,28], ylocs=[32,36,40])
        labels.top_labels = labels.right_labels = False
        labels.xlabel_style = labels.ylabel_style = {"size": 7}
        ax.set_title(f"{DEPTHS[k]} m", fontsize=12, weight="bold", pad=5)
        bar = fig.colorbar(mesh, ax=ax, orientation="horizontal", fraction=.045, pad=.055, shrink=.8, extend="both")
        bar.set_label("°C", fontsize=8); bar.ax.tick_params(labelsize=7)
        black = LineCollection([], colors="black", linewidths=1.5, transform=transform, animated=True)
        ax.add_collection(black)
        black_point, = ax.plot([], [], "o", color="black", ms=BLACK_MARKER_SIZE, mec="white", mew=.8, transform=CRS, animated=True)
        # Red is redrawn AFTER black at every frame, also outside the main period.
        red_full, = ax.plot(main.longitude, main.latitude, color="#bd1735", lw=1.15, transform=CRS, animated=True)
        red_full.set_path_effects([effects.Stroke(linewidth=1.8, foreground="white"), effects.Normal()])
        red_progress, = ax.plot([], [], color="#bd1735", lw=1.65, transform=CRS, animated=True)
        red_point, = ax.plot([], [], "o", color="#bd1735", ms=RED_MARKER_SIZE, mec="white", mew=1.1, transform=CRS, animated=True)
        artists.append((ax, black, black_point, red_full, red_progress, red_point))
    return fig, meshes, artists, clock_label


def render(data, delta, mode, limits, main, cl7):
    count = FPS*SECONDS
    frame_times = observation_frame_times(main,cl7)
    start,end=frame_times[0],frame_times[-1]
    ocean_indices = np.searchsorted(delta.time.values, frame_times, side="right")-1
    assert np.all(ocean_indices >= 0)
    assert np.all(frame_times-delta.time.values[ocean_indices] < np.timedelta64(1,"D"))
    name = f"ianos_cl7_temperature_anomaly_{mode}_stride2_en"
    path = ROOT / f"{name}.mp4"
    black_track = visible_cl7(main, cl7)
    assert not black_track.time.between(main.time.iloc[0], main.time.iloc[-1]).any()
    fig, meshes, artists, clock_label = make_figure(data, delta, mode, limits, main, black_track)
    width, height = fig.canvas.get_width_height()
    command = [shutil.which("ffmpeg"), "-y", "-loglevel", "warning", "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgba",
               "-s",f"{width}x{height}","-r",str(FPS),"-i","-","-an","-c:v","libx264","-preset","fast","-crf","20",
               "-pix_fmt","yuv420p","-movflags","+faststart",str(path)]
    previous_ocean, rows = None, []
    log_path = ROOT / "data" / f"video_render_{name}.log"
    with log_path.open("w", encoding="utf-8") as log:
        process = subprocess.Popen(command, stdin=subprocess.PIPE, stderr=log)
        try:
            for frame, (time, oi) in enumerate(zip(frame_times, ocean_indices)):
                if oi != previous_ocean:
                    for mesh, k in zip(meshes, range(len(DEPTHS))):
                        mesh.set_array(delta.isel(time=int(oi), depth=k).values)
                    fig.canvas.draw(); background = fig.canvas.copy_from_bbox(fig.bbox)
                    previous_ocean = oi
                    print(mode, "field", str(delta.time.values[oi])[:16], flush=True)
                fig.canvas.restore_region(background)
                t = pd.Timestamp(time)
                black_past, red_past = black_track[black_track.time<=t], main[main.time<=t]
                black_segments = gapped_segments(black_past)
                show_red = main.time.iloc[0] <= t <= main.time.iloc[-1]
                show_black = not show_red and not black_past.empty and t-black_past.time.iloc[-1] <= pd.Timedelta(hours=1)
                assert not (show_red and show_black)
                # The clock and marker now have exactly the same source time.
                if show_red:
                    assert red_past.time.iloc[-1] == t
                else:
                    assert show_black and black_past.time.iloc[-1] == t
                for ax, black, black_point, red_full, red_progress, red_point in artists:
                    black.set_segments(black_segments)
                    black_point.set_data([black_past.longitude.iloc[-1]] if show_black else [], [black_past.latitude.iloc[-1]] if show_black else [])
                    red_progress.set_data(red_past.longitude, red_past.latitude)
                    red_point.set_data([red_past.longitude.iloc[-1]] if show_red else [], [red_past.latitude.iloc[-1]] if show_red else [])
                    for artist in [black,black_point,red_full,red_progress,red_point]:
                        ax.draw_artist(artist)
                clock_label.set_text(t.strftime("%Y-%m-%d %H:%M UTC"))
                fig.draw_artist(clock_label)
                rgba = np.asarray(fig.canvas.buffer_rgba())
                process.stdin.write(rgba.tobytes())
                if frame in [0,count//2,count-1]:
                    Image.fromarray(rgba).convert("RGB").save(ROOT / f"video_frame_{name}_{frame:04d}.png")
                reference = delta.time.values[oi]-np.timedelta64(1,"D") if mode=="daily" else BASELINE
                rows.append({"frame":frame,"video_seconds":frame/FPS,"display_time_utc":str(time),
                             "ocean_time_utc":str(delta.time.values[oi]),"reference_time_utc":str(reference),
                             "cl7_points_displayed":len(black_past),"main_points_displayed":len(red_past),
                             "cl7_marker_visible":bool(show_black),"main_marker_visible":bool(show_red),
                             "marker_observation_time_utc":str(time),
                             "active_track":"main" if show_red else "CL7" if show_black else "gap"})
        finally:
            process.stdin.close(); code = process.wait(); plt.close(fig)
        if code:
            raise RuntimeError(f"ffmpeg exited {code}; see {log_path}")
    with (ROOT/f"{name}_frames.csv").open("w", newline="", encoding="utf-8") as handle:
        writer=csv.DictWriter(handle,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    metadata = {"video_file":path.name,"video_bytes":path.stat().st_size,"duration_seconds":SECONDS,"fps":FPS,"frames":count,
                "width":width,"height":height,"depths_m":DEPTHS,"geographic_extent":EXTENT,"colorbar_degC":list(limits),
                "color_scale_policy":"Fixed symmetric +/-3.5 degC; values outside are saturated for display only, indicated by colorbar extension triangles",
                "marker_sizes_points":{"CL7":BLACK_MARKER_SIZE,"main":RED_MARKER_SIZE},
                "start_utc":str(start),"end_utc":str(end),"ocean_timestamps_utc":[str(t) for t in delta.time.values],
                "delta_formula":"T(t)-T(t-24h)" if mode=="daily" else "T(t)-T(2020-09-14T12:00Z)",
                "fixed_initial_reference_utc":str(BASELINE),"initial_reference_note":"Original main-medicane reference retained across expanded CL7 period; earlier fields can be compared to this later baseline",
                "spatial_policy":"All valid native 4DMED cells throughout geographic crop; no RMW bands, radii or cyclone masks",
                "vertical_policy":"Exact levels at source indices 0,2,4,6,8,10; no vertical/spatial averaging or interpolation",
                "temporal_policy":"Latest nominal daily field at or before display time, held until next field. No ocean time interpolation. Nominal timestamps do not establish acquisition support.",
                "track_styles":{"CL7":"black, full reference and progressive trail only outside main interval; gaps >90min and the excluded main period are broken; black marker hidden throughout main interval",
                                "main":"red full reference and progressive trail, redrawn above black every frame"},
                "track_files":{"main":"../ianos.csv","CL7":"../ianos_CL7_full_track.csv"},
                "main_track_interval_utc":[str(main.time.iloc[0]),str(main.time.iloc[-1])],
                "frame_clock":"Upper-right YYYY-MM-DD HH:MM UTC equals the active marker's actual observation time. Main times on 5-minute grid, CL7 times on full hours. Not the held daily ocean-field timestamp.",
                "frame_sampling":"Uniform video targets select preceding observations of composite CL7/main track; exact main boundary times retained. CL7 gaps hold last real observed time and position; no synthetic timestamps or positions.",
                "cl7_points_excluded":len(cl7)-len(black_track),"radius_overlays":False,
                "main_track_sha256":sha256(ROOT.parent/"ianos.csv"),"CL7_sha256":sha256(ROOT.parent/"ianos_CL7_full_track.csv"),
                "source_url":SOURCE,"local_ocean_file":"data/ianos_temperature_cl7_crop.nc",
                "presentation":"Temperature anomaly in English main title; UTC frame date/time at upper right; bold depth headings and colorbar units; no legend or descriptive subtitles",
                "terminology_note":"Anomaly here is a difference from the preceding daily field or fixed initial field, not a climatological anomaly"}
    save_json(ROOT/f"{name}_manifest.json",metadata)
    print(json.dumps({k:metadata[k] for k in ["video_file","video_bytes","start_utc","end_utc","colorbar_degC"]}),flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline",action="store_true")
    parser.add_argument("--mode",choices=["daily","initial","both"],default="both")
    args = parser.parse_args()
    if not shutil.which("ffmpeg"):
        parser.error("ffmpeg is required")
    main_track, cl7 = read_tracks()
    data = load_crop(cl7,args.offline)
    np.testing.assert_array_equal(data.depth,DEPTHS)
    assert np.all(np.diff(data.time.values)==np.timedelta64(1,"D"))
    daily = data.to.diff("time")
    fixed = data.to.sel(time=daily.time)-data.to.sel(time=BASELINE,drop=True)
    np.testing.assert_array_equal(daily.values,np.diff(data.to.values,axis=0))
    assert float(abs(fixed.sel(time=BASELINE)).max())==0
    # Shared fixed display scale; source values remain unchanged beyond limits.
    limits=DELTA_LIMITS
    for mode in (["daily","initial"] if args.mode=="both" else [args.mode]):
        render(data,daily if mode=="daily" else fixed,mode,limits,main_track,cl7)


if __name__=="__main__":
    main()
