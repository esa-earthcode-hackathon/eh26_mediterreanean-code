"""One calendar month before earliest CL7 time, without cyclone overlays.

Original 4DMED levels/crop, same +/-3.5 degC display scale and 18s duration.
Two versions mirror the daily and initial-reference Ianos movies. A preceding
month is a descriptive temporal control, not a verified storm-free sample.
"""

import argparse
import csv
import json
import shutil
import subprocess

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import cartopy.feature as cfeature
import numpy as np
import pandas as pd
from PIL import Image
import xarray as xr

from animate_ianos_cl7 import ROOT, SOURCE, DEPTHS, EXTENT, CRS, FPS, SECONDS, HOLD, DELTA_LIMITS, sha256
from download_and_plot import save_json


def reference_window():
    cl7 = pd.read_csv(ROOT.parent / "ianos_CL7_full_track.csv", usecols=["time"])
    end = pd.to_datetime(cl7.time, utc=True).min().tz_localize(None)
    start = end-pd.DateOffset(months=1)
    return start.to_datetime64().astype("datetime64[ns]"), end.to_datetime64().astype("datetime64[ns]")


def load_reference(start, end, offline):
    first = start.astype("datetime64[D]").astype("datetime64[ns]")+np.timedelta64(12,"h")
    if first>start:
        first-=np.timedelta64(1,"D")
    last = (end-np.timedelta64(1,"ns")).astype("datetime64[D]").astype("datetime64[ns]")+np.timedelta64(12,"h")
    if last>=end:
        last-=np.timedelta64(1,"D")
    requested=np.arange(first-np.timedelta64(1,"D"),last+np.timedelta64(1,"D"),np.timedelta64(1,"D"))
    path=ROOT/"data/temperature_null_month_pre_cl7.nc"
    if path.exists():
        with xr.open_dataset(path,engine="h5netcdf") as source:
            if np.isin(requested,source.time.values).all():
                result=source.sel(time=requested,depth=DEPTHS).load()
                return result
    if offline:
        raise FileNotFoundError("Monthly sample unavailable; run without --offline once")
    with xr.open_zarr(SOURCE,consolidated=True) as source:
        result=source[["to"]].sel(time=requested,depth=DEPTHS,longitude=slice(*EXTENT[:2]),latitude=slice(*EXTENT[2:])).load(scheduler="single-threaded")
    result.attrs.update(source_url=SOURCE,subset_description="Calendar month preceding first CL7 point, full crop and native depths; preceding day retained for first difference")
    for variable in result.variables.values():
        variable.encoding={}
    path.parent.mkdir(parents=True,exist_ok=True)
    result.to_netcdf(path,engine="h5netcdf",encoding={"to":{"dtype":"float32","zlib":True,"complevel":4,"_FillValue":np.nan}})
    return result


def make_figure(data,delta,mode,baseline):
    fig,axes=plt.subplots(2,3,figsize=(16,9),dpi=120,subplot_kw={"projection":CRS})
    fig.subplots_adjust(left=.035,right=.975,top=.89,bottom=.045,hspace=.32,wspace=.10)
    fig.patch.set_facecolor("#f6f8fa")
    title="Reference month | Temperature anomaly from previous day" if mode=="daily" else "Reference month | Temperature anomaly from "+str(baseline.astype("datetime64[m]")).replace("T"," ")+" UTC"
    fig.text(.055,.966,title,fontsize=18,weight="bold",color="#1c343f",va="top")
    clock_label=fig.text(.965,.962,"",fontsize=11,color="#1c343f",ha="right",va="top")
    meshes=[]
    for k,ax in enumerate(axes.flat):
        ax.set_extent(EXTENT,crs=CRS);ax.set_facecolor("#e8f0f5")
        mesh=ax.pcolormesh(data.longitude,data.latitude,delta.isel(time=0,depth=k),shading="auto",cmap="RdBu_r",
                           vmin=DELTA_LIMITS[0],vmax=DELTA_LIMITS[1],transform=CRS)
        meshes.append(mesh)
        ax.add_feature(cfeature.LAND.with_scale("50m"),facecolor="#deded5",edgecolor="none",zorder=3)
        ax.coastlines("50m",linewidth=.5,color="#626a67",zorder=4)
        labels=ax.gridlines(draw_labels=True,linewidth=.3,alpha=.25,xlocs=[12,16,20,24,28],ylocs=[32,36,40])
        labels.top_labels=labels.right_labels=False
        labels.xlabel_style=labels.ylabel_style={"size":7}
        ax.set_title(f"{DEPTHS[k]} m",fontsize=12,weight="bold",pad=5)
        bar=fig.colorbar(mesh,ax=ax,orientation="horizontal",fraction=.045,pad=.055,shrink=.8,extend="both")
        bar.set_label("°C",fontsize=8);bar.ax.tick_params(labelsize=7)
        assert ax.title.get_fontweight()=="bold"
        assert len(ax.lines)==0, "Reference figure must not contain cyclone tracks"
    return fig,meshes,clock_label


def render(data,delta,mode,start,end,baseline):
    frames=FPS*SECONDS; motion_count=frames-2*HOLD
    last=end-np.timedelta64(1,"ns")
    motion=start+(np.linspace(0,1,motion_count)*(last-start).astype("timedelta64[ns]").astype(np.int64)).astype("timedelta64[ns]")
    times=np.r_[np.repeat(start,HOLD),motion,np.repeat(last,HOLD)]
    oi=np.searchsorted(delta.time.values,times,side="right")-1
    assert np.all(oi>=0) and np.all(times<end)
    assert np.all(times-delta.time.values[oi]<np.timedelta64(1,"D"))
    # No track exists in this reference movie: the actual daily ocean timestamp
    # is the only native time to display. Keep the requested window cursor for
    # provenance, but show no invented intermediate hours/minutes on screen.
    requested_times=times.copy()
    times=delta.time.values[oi]
    assert np.isin(times,delta.time.values).all()
    assert (pd.DatetimeIndex(times).hour==12).all()
    assert (pd.DatetimeIndex(times).minute==0).all()
    name=f"reference_month_pre_ianos_delta_{mode}_stride2_en"
    path=ROOT/f"{name}.mp4"
    fig,meshes,clock_label=make_figure(data,delta,mode,baseline)
    width,height=fig.canvas.get_width_height()
    command=[shutil.which("ffmpeg"),"-y","-loglevel","warning","-f","rawvideo","-vcodec","rawvideo","-pix_fmt","rgba",
             "-s",f"{width}x{height}","-r",str(FPS),"-i","-","-an","-c:v","libx264","-preset","fast","-crf","20",
             "-pix_fmt","yuv420p","-movflags","+faststart",str(path)]
    rows=[]; previous=None
    with (ROOT/"data"/f"video_render_{name}.log").open("w",encoding="utf-8") as log:
        process=subprocess.Popen(command,stdin=subprocess.PIPE,stderr=log)
        try:
            for frame,(time,index) in enumerate(zip(times,oi)):
                if index!=previous:
                    for k,mesh in enumerate(meshes):mesh.set_array(delta.isel(time=int(index),depth=k).values)
                    clock_label.set_text(pd.Timestamp(time).strftime("%Y-%m-%d %H:%M UTC"))
                    fig.canvas.draw()
                    rgba=np.asarray(fig.canvas.buffer_rgba()).copy()
                    previous=index
                    print(mode,str(delta.time.values[index])[:16],flush=True)
                process.stdin.write(rgba.tobytes())
                if frame in [0,frames//2,frames-1]:
                    Image.fromarray(rgba).convert("RGB").save(ROOT/f"video_frame_{name}_{frame:04d}.png")
                reference=delta.time.values[index]-np.timedelta64(1,"D") if mode=="daily" else baseline
                rows.append({"frame":frame,"video_seconds":frame/FPS,"display_time_utc":str(time),
                             "requested_window_time_utc":str(requested_times[frame]),
                             "ocean_time_utc":str(delta.time.values[index]),"reference_time_utc":str(reference)})
        finally:
            process.stdin.close();code=process.wait();plt.close(fig)
        if code:raise RuntimeError(f"ffmpeg exited {code}")
    with (ROOT/f"{name}_frames.csv").open("w",newline="",encoding="utf-8") as handle:
        writer=csv.DictWriter(handle,fieldnames=rows[0]);writer.writeheader();writer.writerows(rows)
    metadata={"video_file":path.name,"video_bytes":path.stat().st_size,"duration_seconds":SECONDS,"fps":FPS,"frames":frames,
              "width":width,"height":height,"depths_m":DEPTHS,"geographic_extent":EXTENT,"colorbar_degC":list(DELTA_LIMITS),
              "start_utc":str(start),"end_exclusive_utc":str(end),"calendar_window":"One calendar month before earliest CL7 point",
              "duration_days":float((end-start)/np.timedelta64(1,"D")),
              "displayed_source_time_range_utc":[str(times[0]),str(times[-1])],
              "frame_clock":"Upper right; actual nominal daily ocean-field time, always 12:00 UTC. No cyclone track exists in this control. First displayed field precedes the requested window start under the latest-field convention.",
              "presentation":"English Temperature anomaly title, bold depth headings, UTC source-field timestamp and units only; no cyclone overlays",
              "ocean_timestamps_utc":[str(t) for t in delta.time.values],
              "delta_formula":"T(t)-T(t-24h)" if mode=="daily" else "T(t)-T(initial reference-month field)",
              "fixed_initial_reference_utc":str(baseline),
              "baseline_policy":"Latest nominal 4DMED field not after reference-month start; separate from Ianos fixed reference",
              "color_scale_policy":"Same fixed +/-3.5 degC as Ianos videos; values beyond limits saturated for display only",
              "spatial_policy":"All valid native cells in same full crop; no track, marker, RMW outline or cyclone mask",
              "vertical_policy":"Exact levels at source indices 0,2,4,6,8,10; no interpolation or averaging",
              "temporal_policy":"Latest nominal daily field at or before display time; held until next field; no interpolation",
              "null_reference_limit":"Descriptive preceding-month control; absence of other cyclones/weather disturbances is not verified. Month-long fixed-reference changes and Ianos changes span different durations and seasons.",
              "source_url":SOURCE,"local_ocean_file":"data/temperature_null_month_pre_cl7.nc",
              "CL7_timing_source_sha256":sha256(ROOT.parent/"ianos_CL7_full_track.csv"),
              "saturation_fraction_by_depth":[float((abs(delta.isel(depth=k)).values[np.isfinite(delta.isel(depth=k).values)]>DELTA_LIMITS[1]).mean()) for k in range(len(DEPTHS))]}
    save_json(ROOT/f"{name}_manifest.json",metadata)
    print(json.dumps({k:metadata[k] for k in ["video_file","video_bytes","start_utc","end_exclusive_utc","fixed_initial_reference_utc"]}),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--offline",action="store_true")
    parser.add_argument("--mode",choices=["daily","initial","both"],default="both")
    args=parser.parse_args()
    if not shutil.which("ffmpeg"):parser.error("ffmpeg is required")
    start,end=reference_window();data=load_reference(start,end,args.offline)
    np.testing.assert_array_equal(data.depth,DEPTHS)
    assert np.all(np.diff(data.time.values)==np.timedelta64(1,"D"))
    daily=data.to.diff("time");baseline=daily.time.values[0]
    fixed=data.to.sel(time=daily.time)-data.to.sel(time=baseline,drop=True)
    np.testing.assert_array_equal(daily.values,np.diff(data.to.values,axis=0))
    assert float(abs(fixed.isel(time=0)).max())==0
    assert baseline<=start<baseline+np.timedelta64(1,"D")
    for mode in (["daily","initial"] if args.mode=="both" else [args.mode]):
        render(data,daily if mode=="daily" else fixed,mode,start,end,baseline)


if __name__=="__main__":
    main()
