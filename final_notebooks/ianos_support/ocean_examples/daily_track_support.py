"""Sensitivity of daily track matching to an UNKNOWN ocean time support.

Three assumed 24h windows around the nominal 17 September 12 UTC field.
Offsets -12/0/+12h are scenarios, not measured errors or confidence limits.
Same original ocean field in all scenarios; no temporal interpolation.
Means of track locations and ocean profiles are separate diagnostics.
"""

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import xarray as xr
from pyproj import Transformer

from download_and_plot import ROOT, CRS, basemap, load_geometry
from spatial_aggregation_4dmed import LOCAL_CRS, TIMES, ocean_groups
import shapely


def main():
    nominal = pd.Timestamp("2020-09-17T12:00Z")
    track = pd.read_csv(ROOT.parent / "ianos.csv", parse_dates=["datetime_utc"]).set_index("datetime_utc")
    to_xy = Transformer.from_crs("EPSG:4326", LOCAL_CRS, always_xy=True)
    to_ll = Transformer.from_crs(LOCAL_CRS, "EPSG:4326", always_xy=True)
    with xr.open_dataset(ROOT / "data" / "ianos_temperature_daily_track.nc", engine="h5netcdf") as ds:
        native = ds.to.sel(time=TIMES).load()
    lon, lat = np.meshgrid(native.longitude, native.latitude)
    geometry = load_geometry()
    wet = shapely.contains_xy(geometry, lon, lat) & np.isfinite(native.sel(depth=1)).all("time").values
    x, y = to_xy.transform(lon, lat)
    ids = np.full(wet.shape, -1, dtype=int); ids[wet] = np.arange(wet.sum())
    profiles = {}
    cells = {}
    for scale in [12, 20]:
        count, labels, *_ = ocean_groups(wet, x, y, scale, (0., 0.))
        with xr.open_dataset(ROOT / "data" / f"ianos_4dmed_aggregated_{scale}km_2020-09-17.nc", engine="h5netcdf") as ds:
            assert ds.sizes["cell"] == count
            profiles[scale] = ds.temperature_mean.sel(time=nominal.tz_localize(None)).values[:, labels]
        cells[scale] = labels
    z = native.depth.values
    records = []
    colors = ["#267b9d", "#272727", "#c87828"]
    fig = plt.figure(figsize=(15, 11), layout="constrained")
    grid = fig.add_gridspec(2, 2)
    map_ax = fig.add_subplot(grid[0, :], projection=CRS)
    basemap(map_ax, geometry, (np.array([]), np.array([])))
    map_ax.set_extent([16.4, 22.8, 35.1, 39.3], crs=CRS)
    map_ax.set_title("Traiettorie in finestre assunte di 24 ore · cerchi = media di tutte le posizioni, croci = punto medio degli estremi")
    ax_profile = fig.add_subplot(grid[1, 0])
    ax_spread = fig.add_subplot(grid[1, 1])
    for offset, color in zip([-12, 0, 12], colors):
        centre = nominal + pd.Timedelta(hours=offset)
        begin, end = centre-pd.Timedelta(hours=12), centre+pd.Timedelta(hours=12)
        day = track.loc[begin:end]
        if day.index[0] != begin or day.index[-1] != end:
            raise ValueError("Missing full track window; never silently truncate")
        seconds = (day.index-day.index[0]).total_seconds().to_numpy()
        dt = np.diff(seconds)
        assert np.all(dt > 0)
        weights = np.r_[dt[0]/2, (dt[:-1]+dt[1:])/2, dt[-1]/2]
        np.testing.assert_allclose(weights.sum(), 86400.)
        px, py = to_xy.transform(day.longitude.values, day.latitude.values)
        positions = np.column_stack([px, py])
        mean = np.average(positions, weights=weights, axis=0)
        midpoint = .5*(positions[0]+positions[-1])
        distance = np.linalg.norm(positions-mean, axis=1)/1000
        covariance = (positions-mean).T @ ((positions-mean)*weights[:, None]) / weights.sum()/1e6
        eigenvalues = np.linalg.eigvalsh(covariance)
        centre_lon, centre_lat = to_ll.transform(*mean)
        mid_lon, mid_lat = to_ll.transform(*midpoint)
        label = f"{begin:%d/%m %H} → {end:%d/%m %H} UTC"
        map_ax.plot(day.longitude, day.latitude, color=color, lw=2, label=label, transform=CRS, zorder=7)
        map_ax.plot(centre_lon, centre_lat, "o", color=color, mec="white", ms=9, transform=CRS, zorder=10)
        map_ax.plot(mid_lon, mid_lat, "x", color=color, ms=10, mew=2, transform=CRS, zorder=10)
        iy = np.argmin(abs(native.latitude.values[:,None]-day.latitude.values),axis=0)
        ix = np.argmin(abs(native.longitude.values[:,None]-day.longitude.values),axis=0)
        point_ids = ids[iy, ix]
        valid = point_ids >= 0
        scale_stats = {}
        for scale in [12,20]:
            values = profiles[scale][:, np.maximum(point_ids,0)].copy()
            values[:,~valid] = np.nan
            ok = np.isfinite(values)
            valid_seconds = (ok*weights[None]).sum(axis=1)
            mean_temp = np.divide(np.nansum(values*weights[None],axis=1),valid_seconds,
                                  out=np.full(len(z),np.nan),where=valid_seconds>0)
            scale_stats[str(scale)] = {"temperature_time_weighted_mean_along_positions_C":mean_temp.tolist(),
                                       "valid_residence_fraction_by_depth":(valid_seconds/86400).tolist()}
            # Weights per aggregate cell preserve the track distribution even
            # when a one-profile diagnostic is also computed.
            cell_ids = cells[scale][point_ids[valid]]
            unique = np.unique(cell_ids)
            scale_stats[str(scale)]["residence_weights"] = [{"cell_id":int(i),"fraction_of_24h":float(weights[valid][cell_ids==i].sum()/86400)} for i in unique]
            scale_stats[str(scale)]["missing_surface_residence_fraction"] = float(weights[~valid].sum()/86400)
            np.testing.assert_allclose(sum(r["fraction_of_24h"] for r in scale_stats[str(scale)]["residence_weights"])+scale_stats[str(scale)]["missing_surface_residence_fraction"],1.)
            ax_profile.plot(mean_temp, z, color=color, ls="-" if scale==12 else "--", label=f"{label} · {scale} km")
        record = {"offset_scenario_hours":offset,"begin_utc":begin.isoformat(),"end_utc":end.isoformat(),
                  "mean_position":{"longitude":float(centre_lon),"latitude":float(centre_lat)},
                  "endpoint_midpoint":{"longitude":float(mid_lon),"latitude":float(mid_lat)},
                  "mean_vs_endpoint_midpoint_distance_km":float(np.linalg.norm(mean-midpoint)/1000),
                  "rms_distance_from_mean_km":float(np.sqrt(np.average(distance**2,weights=weights))),
                  "max_distance_from_mean_km":float(distance.max()),
                  "major_minor_spatial_std_km":np.sqrt(eigenvalues[::-1]).tolist(),
                  "aggregate_statistics":scale_stats}
        records.append(record)
        ax_spread.bar(str(offset),record["rms_distance_from_mean_km"],color=color,alpha=.8)
        ax_spread.plot(str(offset),distance.max(),"o",color=color)
    map_ax.legend(loc="lower right",fontsize=9)
    ax_profile.set(ylim=(153,0),xlabel="Temperatura media sulle posizioni (°C)",ylabel="Profondità (m)",
                   title="Sensibilità dell'abbinamento al campo del 17/09 12 UTC\nLinee piene: 12 km · tratteggiate: 20 km")
    ax_profile.legend(fontsize=7);ax_profile.grid(alpha=.2)
    ax_spread.set(xlabel="Traslazione assunta della finestra di 24 ore (h)",ylabel="Distanza dal centro medio (km)",
                  title="Quanto percorso nasconde un solo centro medio?\nBarre: distanza RMS · punti: massima distanza")
    ax_spread.grid(axis="y",alpha=.2)
    fig.suptitle("4DMED | supporto temporale non documentato e distribuzione delle posizioni di Ianos\nTre scenari di abbinamento; stesso campo marino originale, senza interpolazione temporale",fontsize=15)
    fig.supxlabel("Finestre e pesi uniformi nel tempo sono ipotesi di sensibilità, non orari di acquisizione verificati. La dispersione descrive il percorso, non l'errore del centro.\nLe medie dei profili sono diagnostiche aggiuntive: i pesi di permanenza per cella sono conservati per mantenere la distribuzione spaziale.",fontsize=10)
    fig.savefig(ROOT / "daily_track_support.png",dpi=145);plt.close(fig)
    result = {"field_time_utc":nominal.isoformat(),"time_support_status":"Unknown; no time bounds or cell_methods in local source metadata",
              "window_hours":24,"offsets_are":"Sensitivity scenarios, not a measured timing error distribution",
              "spatial_mean_method":"Time-weighted positions in local LAEA projection; trapezoidal weights over track intervals",
              "marine_statistics":"One fixed original 4DMED field; time-weighted sampling along each assumed track window; missing support reported",
              "depths_m":z.tolist(),"scenarios":records}
    (ROOT / "daily_track_support.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps([{k:r[k] for k in ["offset_scenario_hours","mean_vs_endpoint_midpoint_distance_km","rms_distance_from_mean_km","max_distance_from_mean_km"]} for r in records],indent=2))


if __name__ == "__main__":
    main()
