"""Portable entry point used by ianos_workflow.ipynb.

Run without arguments to list stages. --all rebuilds every stage in order.
--plan only lists commands. Downloads and long renders are explicit stages.
All subprocesses use the active interpreter and write inside this bundle.
"""
from pathlib import Path
import argparse
import hashlib
import importlib.metadata
import json
import os
import shutil
import subprocess
import sys

BASE=Path(__file__).resolve().parent
OCEAN=BASE/"ocean_examples"
DEPENDENCIES=["numpy","pandas","xarray","zarr","dask","fsspec","aiohttp","requests",
              "h5netcdf","h5py","matplotlib","cartopy","shapely","pyproj","scipy","pillow","pyarrow"]
STAGES={
    "buffer":[("track_buffer.py","ianos.csv"),("plot_ianos_buffer.py",)],
    "rmw":[("reproduce_rmw.py",)],
    "download":[("ocean_examples/fetch_video_inputs.py","--legacy")],
    "static":[("ocean_examples/download_and_plot.py","--offline")],
    "resolution":[("ocean_examples/diagnose_resolution.py",)],
    "single-day":[("ocean_examples/single_day_4dmed.py",)],
    "aggregation":[("ocean_examples/spatial_aggregation_4dmed.py",),
                   ("ocean_examples/spatial_aggregation_4dmed.py","--core-rmse-tolerance",".15","--output-tag","12km")],
    "along-track":[("ocean_examples/sample_along_track_4dmed.py",)],
    "time-support":[("ocean_examples/daily_track_support.py",)],
    "geometry":[("ocean_examples/check_rmw_geometry.py",)],
    "legacy-videos":[("ocean_examples/animate_ianos.py","--offline"),
                     ("ocean_examples/animate_ianos.py","--offline","--first-four-depths"),
                     ("ocean_examples/animate_ianos.py","--offline","--delta-mode","both"),
                     ("ocean_examples/animate_ianos.py","--offline","--delta-mode","both","--depth-stride","2","--minimal-english")],
    "rmw-videos":[("ocean_examples/replay_archived_videos.py","--mode","rmw")],
    "ianos-videos":[("ocean_examples/animate_ianos_cl7.py","--offline")],
    "reference-video":[("ocean_examples/animate_reference_month.py","--offline","--mode","daily")],
    "reference-initial":[("ocean_examples/replay_archived_videos.py","--mode","reference-initial")],
    "gifs":[("ocean_examples/export_ianos_gifs.py",),
            ("ocean_examples/export_ianos_gifs.py","--reference-month","--mode","daily")],
    "timing-audit":[("ocean_examples/audit_tracks.py",)],
    "tests":[("-m","unittest","discover","-s",".","-p","test_*.py","-v")],
}


def verify_inputs():
    manifest=json.loads((BASE/"migration_manifest.json").read_text(encoding="utf-8"))
    inputs={"ianos.csv","ianos_CL7_full_track.csv","sebastianelli2026_rmw.csv"}
    for record in manifest["files"]:
        if record["path"] in inputs:
            path=BASE/record["path"]
            if hashlib.sha256(path.read_bytes()).hexdigest()!=record["original_sha256"]:
                raise ValueError(f"Preserved input changed: {path.name}")
    return {name:(BASE/name).stat().st_size for name in sorted(inputs)}


def preflight():
    versions={}
    for name in DEPENDENCIES:
        try:versions[name]=importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:versions[name]="MISSING"
    return {"base":str(BASE),"python":sys.version.split()[0],"packages":versions,
            "ffmpeg":shutil.which("ffmpeg"),"ffprobe":shutil.which("ffprobe"),"preserved_inputs":verify_inputs()}


def run(stage,plan=False):
    if stage not in STAGES:
        raise ValueError(f"Unknown stage {stage!r}; choose from {list(STAGES)}")
    verify_inputs()
    (OCEAN/"data").mkdir(exist_ok=True)
    commands=[]
    for args in STAGES[stage]:
        command=[sys.executable,*args]
        commands.append(command)
        print(f"[{stage}] python "+" ".join(args),flush=True)
        if not plan:
            env=dict(os.environ,PYTHONIOENCODING="utf-8",MPLBACKEND="Agg")
            subprocess.run(command,cwd=BASE,env=env,check=True)
    verify_inputs()
    return commands


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stages",nargs="*",choices=[*STAGES])
    parser.add_argument("--all",action="store_true")
    parser.add_argument("--plan",action="store_true")
    parser.add_argument("--check",action="store_true")
    args=parser.parse_args()
    if args.check:
        print(json.dumps(preflight(),indent=2));return
    stages=list(STAGES) if args.all else args.stages
    if not stages:
        print("Stages in execution order:\n"+"\n".join(STAGES));return
    for stage in stages:run(stage,plan=args.plan)


if __name__=="__main__":
    main()
