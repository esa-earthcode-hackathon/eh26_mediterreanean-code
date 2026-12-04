"""Download public ocean inputs; reuse the preserved CL7 snapshot.

Default: bundled CL7 (Ifremer fallback) plus two crops required by current videos.
--legacy also downloads the two older temperature samples used in diagnostics.
Existing CL7 is validated by time/position and never overwritten.
"""

import argparse
import io

import numpy as np
import pandas as pd
import requests

from download_and_plot import ROOT, save_json, load_geometry, download_sample

CL7_URL = "https://data-cersat.ifremer.fr/data/storms/medicanes/tracks/climatology/medicanes_cl7.parquet"
CL7_ID = "track00001702"


def fetch_cl7(refresh=False):
    path=ROOT.parent/"ianos_CL7_full_track.csv"
    if path.exists() and not refresh:
        existing=pd.read_csv(path,parse_dates=["time"])
        if len(existing)!=189 or not existing.time.is_monotonic_increasing:
            raise ValueError("Unexpected bundled CL7; use --refresh-cl7 to compare to source")
        if not (existing.time.dt.minute.eq(0) & existing.time.dt.second.eq(0)).all():
            raise ValueError("CL7 observations must be on whole hours")
        print("Using preserved CL7 snapshot; no track download required",flush=True)
        return
    response=requests.get(CL7_URL,timeout=120)
    response.raise_for_status()
    source=pd.read_parquet(io.BytesIO(response.content))
    selected=source.xs(CL7_ID,level="id").reset_index().sort_values("time")
    # Preserve the exact input selection used by the approved videos. The
    # full 206-point source has no gaps; 17 below-30N points were filtered out.
    filtered=selected.loc[selected.lat>=30].reset_index(drop=True)
    assert len(selected)==206 and len(filtered)==189
    assert (selected.time.diff().dropna()==pd.Timedelta(hours=1)).all()
    path=ROOT.parent/"ianos_CL7_full_track.csv"
    if path.exists():
        existing=pd.read_csv(path,parse_dates=["time"])
        np.testing.assert_array_equal(existing.time.values,filtered.time.values)
        np.testing.assert_allclose(existing[["lon","lat"]],filtered[["lon","lat"]],atol=1e-10)
        print("Validated existing CL7 against public source (latitude >=30 N)",flush=True)
    else:
        filtered.rename(columns={"slp":"pressure"}).to_csv(path,index=False)
        print(f"Downloaded CL7 to {path}",flush=True)
    save_json(ROOT/"data/cl7_download_provenance.json",{
        "url":CL7_URL,"track_id":CL7_ID,"filter":"latitude >= 30 degrees north",
        "source_points":206,"selected_points":189,
        "note":"Source is hourly without gaps. Local 6h/13h steps come from the latitude filter. Existing CSV ancillary columns are preserved; generated CSV includes only source columns needed by videos."})


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tracks-only",action="store_true")
    parser.add_argument("--legacy",action="store_true")
    parser.add_argument("--refresh-cl7",action="store_true",help="Validate preserved CL7 against public Ifremer source")
    args=parser.parse_args()
    (ROOT/"data").mkdir(exist_ok=True)
    fetch_cl7(refresh=args.refresh_cl7)
    if args.tracks_only:return
    from animate_ianos_cl7 import read_tracks,load_crop
    from animate_reference_month import reference_window,load_reference
    _,cl7=read_tracks()
    crop=load_crop(cl7,offline=False);crop.close()
    start,end=reference_window()
    monthly=load_reference(start,end,offline=False);monthly.close()
    if args.legacy:
        from animate_ianos import read_observations,daily_sample
        sample=download_sample(load_geometry(),offline=False);sample.close()
        times,_,_=read_observations()
        sample=daily_sample(times,offline=False);sample.close()
    print("Video inputs ready; downloaded inputs stay ignored by Git",flush=True)


if __name__=="__main__":
    main()
