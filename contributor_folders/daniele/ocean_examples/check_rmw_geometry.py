"""Check km/metre conversion and compare one RMW disc with swept footprints."""

import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import cartopy.feature as cfeature
import numpy as np
import pandas as pd
from shapely.geometry import Polygon

from animate_ianos_cl7 import ROOT, CRS, EXTENT, GEOD, read_tracks, rmw_bands
from download_and_plot import save_json


def main():
    track, _=read_tracks()
    bands,radii,observations,provenance=rmw_bands(track)
    example=pd.Timestamp("2020-09-16T20:20:00")
    row=radii.loc[radii.time==example].iloc[0]
    assert row.rmw_km==74.50
    rings=[];measured=[]
    for factor in [1,2,3]:
        az=np.linspace(0,360,180,endpoint=False)
        lon,lat,_=GEOD.fwd(np.full(len(az),row.longitude),np.full(len(az),row.latitude),az,np.full(len(az),factor*row.rmw_km*1000))
        measured_km=GEOD.inv(np.full(len(az),row.longitude),np.full(len(az),row.latitude),lon,lat)[2]/1000
        np.testing.assert_allclose(measured_km,factor*row.rmw_km,atol=1e-8)
        rings.append(Polygon(np.column_stack([lon,lat])))
        measured.append({"factor":factor,"radius_km":factor*row.rmw_km,"min_measured_radius_km":float(measured_km.min()),"max_measured_radius_km":float(measured_km.max())})
    fig,axes=plt.subplots(1,2,figsize=(14,7),subplot_kw={"projection":CRS},layout="constrained")
    for ax,geometries,title in zip(axes,[rings,bands],["One centre: 16 Sep 2020, 20:20 UTC\nRMW = 74.50 km; diameter = 149 km","Union over the entire main track\nLocal RMW varies from 56.16 to 78.07 km"]):
        ax.set_extent(EXTENT,crs=CRS);ax.set_facecolor("#edf3f7")
        ax.add_feature(cfeature.LAND.with_scale("50m"),facecolor="#deded5",zorder=2)
        ax.coastlines("50m",linewidth=.6,zorder=3)
        for g,style,label in zip(geometries,["-","--",":"],["RMW","2 RMW","3 RMW"]):
            ax.add_geometries([g],CRS,facecolor="none",edgecolor="#604680",linewidth=1.2,linestyle=style,zorder=4)
            ax.plot([],[],color="#604680",ls=style,label=label)
        ax.plot(track.longitude,track.latitude,color="#bd1735",lw=1,transform=CRS,zorder=5)
        ax.plot(row.longitude,row.latitude,"o",color="#bd1735",ms=6,mec="white",transform=CRS,zorder=6)
        # A geodesic 100 km scale bar, not a degrees-to-km approximation.
        bar_lon,bar_lat,_=GEOD.fwd(21,31.0,90,100000)
        ax.plot([21,bar_lon],[31,bar_lat],color="black",lw=2,transform=CRS,zorder=6)
        ax.text((21+bar_lon)/2,31.2,"100 km",ha="center",transform=CRS,fontsize=9,zorder=6)
        grid=ax.gridlines(draw_labels=True,linewidth=.3,alpha=.3,xlocs=[12,16,20,24],ylocs=[32,36,40])
        grid.top_labels=grid.right_labels=False
        ax.set_title(title,fontsize=11)
        ax.legend(loc="lower left",fontsize=9)
    fig.suptitle("RMW geometry check | instantaneous discs and swept areas",fontsize=16)
    fig.supxlabel("Same map extent. Red: main Ianos track; dot: example centre. These are geometric overlays centred on our track, not a reconstruction of the visible eye.",fontsize=9)
    fig.savefig(ROOT/"rmw_geometry_check.png",dpi=160);plt.close(fig)
    single_area=abs(GEOD.geometry_area_perimeter(rings[0])[0])/1e6
    swept_area=abs(GEOD.geometry_area_perimeter(bands[0])[0])/1e6
    result={"example_time_utc":str(example),"centre":{"longitude":float(row.longitude),"latitude":float(row.latitude)},
            "geodesic_radius_checks":measured,"single_rmw_disc_area_km2":single_area,"whole_track_rmw_union_area_km2":swept_area,
            "swept_to_single_area_ratio":swept_area/single_area,"provenance":provenance,
            "interpretation":"RMW is a radius from rotational centre to strongest winds. A whole-track union is not an instantaneous eye or cyclone area; our track centres need not equal paper MeRCAD centres."}
    save_json(ROOT/"rmw_geometry_check.json",result)
    print(json.dumps(result,indent=2))


if __name__=="__main__":
    main()
