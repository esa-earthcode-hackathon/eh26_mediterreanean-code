"""Reproduce the observed-RMW study without changing either input track."""
from pathlib import Path
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from medicane_rmw import load_sebastianelli_rmw, attach_sebastianelli_rmw, medicane_radius
from hurricane_track_matchup import thin_track
from hurricane_profile_plots import plot_rmw_radius


def main():
    base=Path(__file__).resolve().parent
    out=base/"rmw_estimates"
    out.mkdir(exist_ok=True)
    observed=load_sebastianelli_rmw()
    for k in (2,3,4,5):
        observed[f"R_{k}rmw_km"]=medicane_radius(observed.rmw_km,k).radius_km.to_numpy()
    observed.to_csv(out/"observed_radii.csv",index=False)
    raw=pd.read_csv(base/"ianos.csv")
    track=raw[["datetime_utc","latitude","longitude"]].rename(columns={"datetime_utc":"time","latitude":"lat","longitude":"lon"})
    track["time"]=pd.to_datetime(track.time,utc=True).dt.tz_localize(None)
    assert track.time.diff().dropna().eq(pd.Timedelta(minutes=5)).all()
    radii=attach_sebastianelli_rmw(track,"Ianos",phase="all",max_rmw_gap_hours=36,rmw_factor=3)
    np.testing.assert_allclose(radii.radius_km,3*radii.rmw_km,equal_nan=True)
    fig=plot_rmw_radius(radii,load_sebastianelli_rmw("Ianos"),"Ianos: RMW osservato e scenari del raggio oceanico")
    fig.savefig(out/"ianos_rmw_radius.png",dpi=150)
    plt.close(fig)
    kept,daily=thin_track(radii,rmw_factor=3,overlap_scope="day",target_overlap=.30,missing_rmw="drop",verbose=False)
    kept.to_csv(out/"ianos_thinned.csv",index=False)
    daily.to_csv(out/"ianos_daily.csv")
    print(radii.rmw_method.value_counts().to_string())
    print(daily.to_string())


if __name__=="__main__":
    main()
