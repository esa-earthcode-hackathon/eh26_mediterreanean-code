"""Rebuild superseded layouts using their preserved frame tables and manifests.

RMW movies predate exclusive track phases and the UTC clock. The initial-reference
control also predates the clock. Keep these layouts separate from current movies.
Reproduction preserves scientific values and schedules, not encoder byte identity.
"""
import argparse
import json
import shutil
import subprocess
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from PIL import Image

import animate_ianos_cl7 as cyclone
import animate_reference_month as control
from download_and_plot import ROOT,save_json

ARCHIVE=ROOT.parent/"provenance"


def rebuild(stem,preview_only=False):
    metadata=json.loads((ARCHIVE/f"{stem}_manifest.json").read_text(encoding="utf-8"))
    rows=pd.read_csv(ARCHIVE/f"{stem}_frames.csv")
    times=pd.to_datetime(rows.ocean_time_utc).values.astype("datetime64[ns]")
    is_rmw=stem.startswith("ianos_cl7")
    mode="daily" if "delta_daily" in stem else "initial"
    if is_rmw:
        main,cl7=cyclone.read_tracks()
        data=cyclone.load_crop(cl7,offline=True)
        bands,_,_,_=cyclone.rmw_bands(main)
        delta=data.to.diff("time") if mode=="daily" else data.to.sel(time=np.unique(times))-data.to.sel(time=cyclone.BASELINE,drop=True)
        fig,meshes,artists,clock=cyclone.make_figure(data,delta,mode,metadata["colorbar_degC"],main,cl7)
        for ax,*_ in artists:
            for geom,style in zip(bands,["-","--",":"]):
                ax.add_geometries([geom],crs=cyclone.CRS,facecolor="none",edgecolor="#7754a5",linewidth=.9,linestyle=style,zorder=5)
        fig.texts[0].set_text("Ianos | ΔT from previous day" if mode=="daily" else "Ianos | ΔT from 2020-09-14 12:00 UTC")
    else:
        start,end=control.reference_window()
        data=control.load_reference(start,end,offline=True)
        baseline=np.datetime64(metadata["fixed_initial_reference_utc"],"ns")
        delta=data.to.sel(time=np.unique(times))-data.to.sel(time=baseline,drop=True)
        fig,meshes,clock=control.make_figure(data,delta,"initial",baseline)
        fig.texts[0].set_text("Reference month | ΔT from "+str(baseline.astype("datetime64[m]")).replace("T"," ")+" UTC")
    clock.set_text("")
    width,height=fig.canvas.get_width_height()
    path=ROOT/f"{stem}.mp4"
    fps=metadata["fps"]
    command=[shutil.which("ffmpeg"),"-y","-loglevel","warning","-f","rawvideo","-vcodec","rawvideo",
             "-pix_fmt","rgba","-s",f"{width}x{height}","-r",str(fps),"-i","-","-an","-c:v","libx264",
             "-preset","fast","-crf","20","-pix_fmt","yuv420p","-movflags","+faststart",str(path)]
    wanted=[0,len(rows)//2,len(rows)-1] if preview_only else range(len(rows))
    previous=None
    process=None
    log_path=ROOT/"data"/f"video_render_replay_{stem}.log"
    log_path.parent.mkdir(exist_ok=True)
    with log_path.open("w",encoding="utf-8") as log:
        if not preview_only:process=subprocess.Popen(command,stdin=subprocess.PIPE,stderr=log)
        try:
            for i in wanted:
                row=rows.iloc[i]
                oi=int(np.searchsorted(delta.time.values,times[i]))
                assert delta.time.values[oi]==times[i]
                if oi!=previous:
                    for k,mesh in enumerate(meshes):mesh.set_array(delta.isel(time=oi,depth=k).values)
                    fig.canvas.draw();background=fig.canvas.copy_from_bbox(fig.bbox);previous=oi
                fig.canvas.restore_region(background)
                if is_rmw:
                    t=pd.Timestamp(row.display_time_utc)
                    black=cl7.loc[cl7.time<=t];red=main.loc[main.time<=t]
                    assert len(black)==row.cl7_points_displayed and len(red)==row.main_points_displayed
                    for ax,line,point,full,progress,red_point in artists:
                        line.set_segments(cyclone.gapped_segments(black))
                        point.set_data([black.longitude.iloc[-1]] if row.cl7_marker_visible else [],[black.latitude.iloc[-1]] if row.cl7_marker_visible else [])
                        progress.set_data(red.longitude,red.latitude)
                        red_point.set_data([red.longitude.iloc[-1]] if row.main_marker_visible else [],[red.latitude.iloc[-1]] if row.main_marker_visible else [])
                        for item in [line,point,full,progress,red_point]:ax.draw_artist(item)
                rgba=np.asarray(fig.canvas.buffer_rgba())
                if process:process.stdin.write(rgba.tobytes())
                if i in [0,len(rows)//2,len(rows)-1]:Image.fromarray(rgba).convert("RGB").save(ROOT/f"video_frame_replay_{stem}_{i:04d}.png")
        finally:
            if process:
                process.stdin.close();code=process.wait()
            plt.close(fig);data.close()
        if process and code:raise RuntimeError(f"FFmpeg failed; see {log_path}")
    if not preview_only:
        metadata.update(video_bytes=path.stat().st_size,replayed_from_preserved_frame_table=f"../provenance/{stem}_frames.csv",
                        reproduction_note="Scientific values, field times and historical layout replayed. Encoded bytes may differ by software version.")
        save_json(ROOT/f"{stem}_manifest.json",metadata)
        shutil.copyfile(ARCHIVE/f"{stem}_frames.csv",ROOT/f"{stem}_frames.csv")
    print(f"Replayed {stem}: {len(wanted)} frames",flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode",choices=["rmw","reference-initial"],required=True)
    parser.add_argument("--preview-only",action="store_true")
    args=parser.parse_args()
    stems=[f"ianos_cl7_delta_{mode}_rmw_stride2_en" for mode in ["daily","initial"]] if args.mode=="rmw" else ["reference_month_pre_ianos_delta_initial_stride2_en"]
    for stem in stems:rebuild(stem,args.preview_only)


if __name__=="__main__":
    main()
