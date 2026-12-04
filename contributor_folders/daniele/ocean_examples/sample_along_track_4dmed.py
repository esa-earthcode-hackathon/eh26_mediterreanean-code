"""Compare moving-centre sampling and spatial aggregation on one 4DMED day.

At each track time sample the nearest native cell, or its containing aggregate
component, then blend the two daily endpoint values at THAT SAME position.
No averaging of successive centres and no spatial interpolation of aggregates.
"""

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import shapely
import xarray as xr
from pyproj import Transformer

from download_and_plot import ROOT, CRS, basemap, load_geometry
from spatial_aggregation_4dmed import LOCAL_CRS, TIMES, ocean_groups


def main():
    with xr.open_dataset(ROOT / "data" / "ianos_temperature_daily_track.nc", engine="h5netcdf") as ds:
        native = ds.to.sel(time=TIMES).load()
    geometry = load_geometry()
    lon, lat = np.meshgrid(native.longitude, native.latitude)
    wet = shapely.contains_xy(geometry, lon, lat) & np.isfinite(native.sel(depth=1)).all("time").values
    x, y = Transformer.from_crs("EPSG:4326", LOCAL_CRS, always_xy=True).transform(lon, lat)
    track = pd.read_csv(ROOT.parent / "ianos.csv", parse_dates=["datetime_utc"]).set_index("datetime_utc")
    track = track.loc["2020-09-17T12:00Z":"2020-09-18T12:00Z"]
    times = track.index.tz_localize(None).values
    alpha = ((times - TIMES[0]) / (TIMES[1] - TIMES[0])).astype(float)
    # Native-cell lookup preserves missing coastal values instead of snapping
    # a land position to the closest ocean column.
    iy = np.argmin(abs(native.latitude.values[:, None] - track.latitude.values), axis=0)
    ix = np.argmin(abs(native.longitude.values[:, None] - track.longitude.values), axis=0)
    ids = np.full(wet.shape, -1, dtype=int); ids[wet] = np.arange(wet.sum())
    point_ids = ids[iy, ix]
    valid_surface = point_ids >= 0
    data = native.values[:, :, wet]
    data = np.where(np.isfinite(data).all(axis=0)[None], data, np.nan)
    def blend(endpoints):
        sampled = endpoints[:, :, np.maximum(point_ids, 0)]
        value = (1-alpha)[None] * sampled[0] + alpha[None] * sampled[1]
        value[:, ~valid_surface] = np.nan
        return value
    moving = {4: blend(data)}
    for scale in [12, 20]:
        count, labels, *_ = ocean_groups(wet, x, y, scale, (0., 0.))
        with xr.open_dataset(ROOT / "data" / f"ianos_4dmed_aggregated_{scale}km_2020-09-17.nc", engine="h5netcdf") as ds:
            assert ds.sizes["cell"] == count
            np.testing.assert_array_equal(ds.time.values, TIMES)
            moving[scale] = blend(ds.temperature_mean.values[:, :, labels])
    mid = int(np.argmin(abs(alpha-.5)))
    fixed_endpoints = native.values[:, :, iy[mid], ix[mid]]
    fixed = (1-alpha)[None]*fixed_endpoints[0, :, None] + alpha[None]*fixed_endpoints[1, :, None]
    diagnostics = {}
    for scale in [12, 20]:
        mask = np.isfinite(moving[4]) & np.isfinite(moving[scale])
        error = moving[scale] - moving[4]
        rmse = np.sqrt(np.divide(np.nansum(np.where(mask, error**2, np.nan), axis=1), mask.sum(axis=1),
                                out=np.full(len(native.depth), np.nan), where=mask.sum(axis=1)>0))
        diagnostics[str(scale)] = {"rmse_by_depth_C": rmse.tolist(), "valid_track_samples_by_depth": mask.sum(axis=1).tolist(),
                                  "surface_rmse_C": float(rmse[0])}
    fig = plt.figure(figsize=(14, 10), layout="constrained")
    grid = fig.add_gridspec(2, 2)
    ax = fig.add_subplot(grid[0, 0], projection=CRS)
    basemap(ax, geometry, (track.longitude, track.latitude))
    ax.plot(native.longitude.values[ix[mid]], native.latitude.values[iy[mid]], "ko", transform=CRS, zorder=10)
    ax.set_title("Rosso: centro mobile nelle 24 ore\nPunto nero: colonna fissa di confronto")
    colors = {4:"#333333", 12:"#167fa0", 20:"#d47d29"}
    for pos, depth in [((0, 1), 1), ((1, 0), 29)]:
        ax = fig.add_subplot(grid[pos])
        zi = int(np.flatnonzero(native.depth.values == depth)[0])
        for scale in [4, 12, 20]:
            ax.plot(times, moving[scale][zi], color=colors[scale], label="Centro mobile · originale ~4 km" if scale==4 else f"Centro mobile · media {scale} km", lw=1.4)
        ax.plot(times, fixed[zi], color="#8d488e", ls="--", label="Colonna fissa · originale ~4 km")
        ax.set(title=f"Temperatura a {depth} m", ylabel="Temperatura interpolata (°C)", xlim=(TIMES[0],TIMES[1]))
        ax.xaxis.set_major_locator(mdates.HourLocator(byhour=[0,6,12,18]))
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%d/%m\n%H:%M"))
        ax.grid(alpha=.2); ax.legend(fontsize=8)
    ax = fig.add_subplot(grid[1, 1])
    for scale in [12,20]:
        ax.plot(diagnostics[str(scale)]["rmse_by_depth_C"], native.depth, color=colors[scale], label=f"{scale} km")
    ax.set(ylim=(153,0),xlabel="RMSE campionamento mobile rispetto a ~4 km (°C)",ylabel="Profondità (m)",
           title="Effetto della sola aggregazione spaziale\nStessa traccia e stessa interpolazione temporale")
    ax.grid(alpha=.2); ax.legend()
    fig.suptitle("4DMED | campionare lungo la traccia e aggregare nello spazio\n17/09/2020 12 UTC → 18/09/2020 12 UTC · due soli campi originali",fontsize=15)
    fig.supxlabel("Ogni punto usa la sua posizione attuale su entrambi i campi giornalieri. Nessuna media lungo la traiettoria; campioni mancanti lasciati vuoti.\nLe curve mobili combinano variazioni spaziali e interpolazione nel tempo; non ricostruiscono l'evoluzione subgiornaliera osservata.",fontsize=10)
    fig.savefig(ROOT / "along_track_12km_20km.png",dpi=145);plt.close(fig)
    result = {"native_times_utc":[str(t) for t in TIMES], "depths_m":native.depth.values.tolist(),
              "sampling":"nearest native cell; aggregate uses its connected tile component; temporal blend uses same current position in both daily fields",
              "aggregation_origins":"zero shifts only; four-origin spatial diagnostics are in spatial_aggregation_results*.json",
              "track_samples":len(times),"surface_valid_track_samples":int(valid_surface.sum()),
              "sample_dependence":"Five-minute samples are correlated; RMSE describes this track sampling and is not an independent-sample uncertainty",
              "fixed_column":{"longitude":float(native.longitude.values[ix[mid]]),"latitude":float(native.latitude.values[iy[mid]])},
              "metrics":diagnostics}
    (ROOT / "along_track_12km_20km.json").write_text(json.dumps(result,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    print(json.dumps({"track_samples":len(times),"valid_surface":int(valid_surface.sum()),
                      "surface_rmse_C":{s:d["surface_rmse_C"] for s,d in diagnostics.items()}},indent=2))


if __name__ == "__main__":
    main()
