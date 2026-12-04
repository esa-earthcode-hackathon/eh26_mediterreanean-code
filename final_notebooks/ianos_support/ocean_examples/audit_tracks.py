"""Recompute native track timing and verify the current Ianos frame clocks."""
import pandas as pd
import numpy as np
from download_and_plot import ROOT,save_json


def describe(values,minutes):
    t=pd.DatetimeIndex(pd.to_datetime(values,utc=True)).tz_localize(None)
    steps=t[1:]-t[:-1]
    expected=pd.Timedelta(minutes=minutes)
    gaps=[{"previous_utc":str(t[i]),"next_utc":str(t[i+1]),"step_hours":float(step/pd.Timedelta(hours=1))}
          for i,step in enumerate(steps) if step!=expected]
    assert t.is_monotonic_increasing and t.is_unique
    aligned=((t.minute%minutes==0)&(t.second==0)).all() if minutes<60 else ((t.minute==0)&(t.second==0)).all()
    assert aligned
    return {"rows":len(t),"start_utc":str(t[0]),"end_utc":str(t[-1]),"expected_step_minutes":minutes,
            "minute_values":sorted(set(t.minute.tolist())),"all_aligned":True,"unique_monotonic":True,"gaps":gaps}


def main():
    main=pd.read_csv(ROOT.parent/"ianos.csv")
    cl7=pd.read_csv(ROOT.parent/"ianos_CL7_full_track.csv")
    result={"Demetra":describe(main.datetime_utc,5),"CL7":describe(cl7.time,60)}
    result["CL7"].update(upstream_source="https://data-cersat.ifremer.fr/data/storms/medicanes/tracks/climatology/medicanes_cl7.parquet",
                          upstream_points=206,upstream_cadence="Continuous hourly; minutes and seconds zero",
                          local_filter="latitude >=30 N; excludes 17 points; the reported 6h/13h steps are caused by this filter")
    for mode in ["daily","initial"]:
        frames=pd.read_csv(ROOT/f"ianos_cl7_temperature_anomaly_{mode}_stride2_en_frames.csv")
        time=pd.to_datetime(frames.display_time_utc,utc=True)
        np.testing.assert_array_equal(time.values,pd.to_datetime(frames.marker_observation_time_utc,utc=True).values)
        main_phase=frames.main_marker_visible
        assert time[main_phase].isin(pd.to_datetime(main.datetime_utc,utc=True)).all()
        assert time[~main_phase].isin(pd.to_datetime(cl7.time,utc=True)).all()
        assert not (frames.main_marker_visible & frames.cl7_marker_visible).any()
        assert (frames.main_marker_visible | frames.cl7_marker_visible).all()
        assert len(frames)==432
    result["video_policy"]="All 432 frame timestamps drawn from active-track observations; same timestamp for displayed clock, marker position and daily-field selection; CL7 gaps hold last real observation"
    save_json(ROOT/"track_timing_audit.json",result)
    print("Demetra, CL7 and both current 432-frame clock tables verified")


if __name__=="__main__":
    main()
