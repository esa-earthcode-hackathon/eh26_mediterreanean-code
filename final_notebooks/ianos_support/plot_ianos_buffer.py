"""Draw Ianos and its buffer in the geographic context of the Mediterranean."""

import csv
import json
from pathlib import Path

import cartopy.crs as ccrs
import cartopy.feature as cfeature
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patheffects as path_effects
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from shapely.geometry import shape


def main():
    folder = Path(__file__).resolve().parent
    with (folder / "ianos.csv").open(encoding="utf-8-sig", newline="") as handle:
        track = sorted(csv.DictReader(handle), key=lambda row: row["datetime_utc"])
    area = json.loads((folder / "ianos_buffer_200km.geojson").read_text(encoding="utf-8"))
    stats = json.loads((folder / "ianos_buffer_200km.metadata.json").read_text(encoding="utf-8"))
    lons = [float(row["longitude"]) for row in track]
    lats = [float(row["latitude"]) for row in track]

    geographic = ccrs.PlateCarree()
    fig = plt.figure(figsize=(16, 10.5), facecolor="#f7f8fa")
    ax = fig.add_axes([0.045, 0.13, 0.91, 0.76], projection=ccrs.Mercator(central_longitude=18))
    ax.set_extent([6, 31, 29, 43], crs=geographic)
    ax.set_facecolor("#e9f2f7")
    # Natural Earth '50m' means 1:50 million, not 50 metres.
    ax.add_feature(cfeature.LAND.with_scale("50m"), facecolor="#e3dfd3", edgecolor="none", zorder=1)
    for feature in area["features"]:
        geometry = shape(feature["geometry"])
        ax.add_geometries([geometry], crs=geographic, facecolor="#22a6bb", edgecolor="none", alpha=0.25, zorder=2)
        ax.add_geometries([geometry], crs=geographic, facecolor="none", edgecolor="#087f96", linewidth=1.8, zorder=4)
    ax.coastlines(resolution="50m", linewidth=0.8, color="#626a67", zorder=3)
    ax.add_feature(cfeature.BORDERS.with_scale("50m"), linewidth=0.5, edgecolor="#9b9d92", zorder=3)
    ax.plot(lons, lats, transform=geographic, color="#c13f2b", linewidth=1.6, zorder=6)
    for lon, lat, label, marker, offset in [
        (lons[0], lats[0], "Inizio · 14 set", "o", (12, -15)),
        (lons[-1], lats[-1], "Fine · 18 set", "s", (12, -20)),
    ]:
        ax.plot(lon, lat, marker=marker, markersize=7, markeredgecolor="white", color="#c13f2b", transform=geographic, zorder=7)
        ax.annotate(label, xy=(lon, lat), xycoords=geographic._as_mpl_transform(ax),
                    xytext=offset, textcoords="offset points", fontsize=10, color="#92321f",
                    bbox={"facecolor": "white", "edgecolor": "none", "alpha": 0.85, "pad": 3}, zorder=8)

    for label, lon, lat in [
        ("ITALIA", 13.1, 41.5), ("Sicilia", 14.1, 37.5), ("Sardegna", 8.9, 40.1),
        ("GRECIA", 22.8, 39.9), ("Creta", 24.9, 35.05),
        ("TUNISIA", 9.5, 34.6), ("LIBIA", 18.5, 30.0), ("TURCHIA", 29.0, 38.8),
    ]:
        text = ax.text(lon, lat, label, transform=geographic, ha="center", fontsize=10,
                       color="#535b50", zorder=5)
        text.set_path_effects([path_effects.withStroke(linewidth=2.5, foreground="#f7f7f1", alpha=0.8)])
    ax.text(17.5, 37.8, "Mar Ionio", transform=geographic, fontsize=11, fontstyle="italic", color="#537e94")
    ax.text(11.9, 35.4, "Mar Mediterraneo", transform=geographic, fontsize=11, fontstyle="italic", color="#537e94", ha="center")
    grid = ax.gridlines(draw_labels=True, linewidth=0.5, color="#7c929d", alpha=0.35,
                        xlocs=range(6, 32, 3), ylocs=range(30, 44, 2))
    grid.top_labels = False
    grid.right_labels = False
    grid.xlabel_style = grid.ylabel_style = {"size": 9, "color": "#52616b"}
    ax.legend(handles=[
        Line2D([], [], color="#c13f2b", linewidth=2, label="Traccia di Ianos"),
        Patch(facecolor="#b0dce2", edgecolor="#087f96", label=f"Fascia di {stats['radius_km']:g} km"),
        Patch(facecolor="#e3dfd3", edgecolor="#626a67", label="Terraferma"),
    ], loc="lower left", framealpha=0.97, fontsize=10)
    fig.text(0.06, 0.947, "Ianos | traccia e fascia di 200 km", fontsize=23, weight="bold", color="#1c343f")
    fig.text(0.06, 0.914, "Mediterraneo centrale e orientale · 14–18 settembre 2020", fontsize=12, color="#526774")
    fig.text(0.06, 0.065, "Fascia complessiva: unione dei dischi geodetici WGS84 intorno ai centri osservati. Include mare e terraferma.", fontsize=10, color="#526774")
    fig.text(0.06, 0.041, "Coste e confini: Natural Earth, scala 1:50 milioni · Proiezione Mercatore", fontsize=9, color="#6e7c84")
    output = folder / "ianos_buffer_200km.png"
    fig.savefig(output, dpi=180, facecolor=fig.get_facecolor())
    plt.close(fig)
    print(output)


if __name__ == "__main__":
    main()
