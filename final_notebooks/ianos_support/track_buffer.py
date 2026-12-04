"""Geodesic point buffers and regularly spaced boundary samples (WGS84)."""

import argparse
import bisect
import csv
import json
import math
from datetime import datetime, timezone
from itertools import accumulate
from pathlib import Path

from pyproj import Geod
from shapely.geometry import Polygon, mapping
from shapely.geometry.polygon import orient
from shapely.ops import unary_union


GEOD = Geod(ellps="WGS84")
FIELDS = ["polygon_id", "ring_id", "point_id", "is_hole", "longitude", "latitude"]
CIRCLE_VERTICES = 720


def read_track(input_csv):
    """Read and validate a CSV, returning positions sorted by UTC timestamp."""
    track = []
    with Path(input_csv).open(encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"datetime_utc", "longitude", "latitude"}
        if not required.issubset(reader.fieldnames or []):
            raise ValueError("Il CSV deve contenere datetime_utc, longitude, latitude.")
        for line, row in enumerate(reader, start=2):
            try:
                lon, lat = float(row["longitude"]), float(row["latitude"])
                timestamp = datetime.fromisoformat(row["datetime_utc"].strip().replace("Z", "+00:00"))
                if timestamp.utcoffset() is None:
                    raise ValueError("datetime_utc deve includere Z o un offset UTC")
                if not (math.isfinite(lon) and math.isfinite(lat)):
                    raise ValueError("coordinate non finite")
                if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                    raise ValueError("coordinate fuori intervallo WGS84")
            except (TypeError, ValueError, AttributeError) as exc:
                raise ValueError(f"Riga {line} non valida: {exc}") from exc
            track.append((timestamp.astimezone(timezone.utc), lon, lat))
    if not track:
        raise ValueError("Il CSV non contiene posizioni.")
    return sorted(track, key=lambda position: position[0])


def _track_spacing(track):
    if len(track) < 2:
        return 0.0
    distances = [
        GEOD.inv(a[1], a[2], b[1], b[2])[2]
        for a, b in zip(track, track[1:])
    ]
    # Include stationary observations: this is the mean over all temporal steps.
    return math.fsum(distances) / len(distances)


def _circle(lon, lat, radius_m):
    # Keep topology away from poles and the longitude discontinuity. This
    # implementation targets regional tracks, including the Mediterranean.
    if abs(lat) >= 80 or radius_m >= GEOD.inv(lon, lat, lon, 90 if lat >= 0 else -90)[2]:
        raise ValueError("Tracce polari non supportate (centri richiesti tra -80 e 80 gradi).")
    azimuths = [i * 360 / CIRCLE_VERTICES for i in range(CIRCLE_VERTICES)]
    lons, lats, _ = GEOD.fwd(
        [lon] * CIRCLE_VERTICES, [lat] * CIRCLE_VERTICES,
        azimuths, [radius_m] * CIRCLE_VERTICES,
    )
    if max(lons) - min(lons) > 180:
        raise ValueError("Buffer attraverso l'antimeridiano non supportati.")
    return Polygon(zip(lons, lats))


def _sample_ring(ring, spacing_m):
    coordinates = list(ring.coords)
    starts, ends = coordinates[:-1], coordinates[1:]
    azimuths, _, distances = GEOD.inv(
        [p[0] for p in starts], [p[1] for p in starts],
        [p[0] for p in ends], [p[1] for p in ends],
    )
    cumulative = [0.0] + list(accumulate(distances))
    perimeter = cumulative[-1]
    # At least 16 samples preserve a useful outline if spacing is very large.
    count = max(16, math.ceil(perimeter / spacing_m))
    step = perimeter / count
    points = []
    for i in range(count):
        distance = i * step
        segment = min(bisect.bisect_right(cumulative, distance) - 1, len(starts) - 1)
        lon, lat, _ = GEOD.fwd(
            *starts[segment], azimuths[segment], distance - cumulative[segment]
        )
        points.append((lon, lat))
    return points, perimeter, step


def _build_buffer(input_csv, radius_km, spacing_km):
    if not math.isfinite(radius_km) or not 0 < radius_km <= 1000:
        raise ValueError("radius_km deve essere positivo e non superiore a 1000 km.")
    if spacing_km is not None and (not math.isfinite(spacing_km) or spacing_km <= 0):
        raise ValueError("spacing_km deve essere finito e positivo.")
    track = read_track(input_csv)
    mean_spacing_m = _track_spacing(track)
    spacing_m = mean_spacing_m if spacing_km is None else spacing_km * 1000
    if spacing_m <= 0:
        raise ValueError("Traccia ferma o singolo punto: specificare spacing_km / --spacing-km.")
    if max(p[1] for p in track) - min(p[1] for p in track) > 180:
        raise ValueError("Tracce attraverso l'antimeridiano non supportate.")

    # Distances and circle vertices are geodesic. Shapely only merges the
    # finely faceted polygons; no distance is ever interpreted as degrees.
    centers = sorted({(position[1], position[2]) for position in track})
    geometry = unary_union([_circle(lon, lat, radius_km * 1000) for lon, lat in centers])
    if geometry.is_empty or not geometry.is_valid:
        raise ValueError("Impossibile costruire una geometria valida.")
    polygons = [geometry] if geometry.geom_type == "Polygon" else list(geometry.geoms)
    polygons.sort(key=lambda poly: poly.bounds)
    points, ring_stats, features = [], [], []
    for polygon_id, polygon in enumerate(polygons):
        polygon = orient(polygon, sign=1.0)
        features.append({
            "type": "Feature",
            "properties": {"polygon_id": polygon_id, "radius_km": radius_km},
            "geometry": mapping(polygon),
        })
        for ring_id, ring in enumerate([polygon.exterior, *polygon.interiors]):
            samples, perimeter, step = _sample_ring(ring, spacing_m)
            for point_id, (lon, lat) in enumerate(samples):
                points.append({
                    "polygon_id": polygon_id, "ring_id": ring_id,
                    "point_id": point_id, "is_hole": int(ring_id > 0),
                    "longitude": lon, "latitude": lat,
                })
            ring_stats.append({
                "polygon_id": polygon_id, "ring_id": ring_id,
                "is_hole": bool(ring_id), "point_count": len(samples),
                "perimeter_km": perimeter / 1000, "step_along_boundary_km": step / 1000,
            })
    metadata = {
        "input_csv": str(input_csv), "crs": "EPSG:4326", "ellipsoid": "WGS84",
        "method": "union_of_geodesic_disks_at_observed_centers",
        "radius_km": radius_km, "circle_vertices": CIRCLE_VERTICES,
        "track_point_count": len(track), "unique_center_count": len(centers),
        "start_utc": track[0][0].isoformat(), "end_utc": track[-1][0].isoformat(),
        "mean_track_spacing_km": mean_spacing_m / 1000,
        "target_spacing_km": spacing_m / 1000, "boundary_point_count": len(points),
        "polygon_count": len(polygons), "rings": ring_stats,
    }
    return points, {"type": "FeatureCollection", "features": features}, metadata


def generate_buffer_points(input_csv, radius_km=200.0, spacing_km=None):
    """Return ordered boundary points as a list of dictionaries.

    Input columns: datetime_utc (timezone required), longitude, latitude.
    Coordinates are WGS84 degrees. Spacing defaults to the mean geodesic
    distance between consecutive observations sorted by time, including zeros.
    Group by (polygon_id, ring_id) and order by point_id to draw each ring;
    close it by repeating its first point. is_hole=1 marks an interior boundary.
    The result samples the boundary, not the interior of the affected area.
    """
    return _build_buffer(input_csv, radius_km, spacing_km)[0]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input_csv", type=Path)
    parser.add_argument("--radius-km", type=float, default=200.0)
    parser.add_argument("--spacing-km", type=float, default=None)
    parser.add_argument("--output", type=Path, help="CSV di output; GeoJSON e JSON usano lo stesso nome base.")
    args = parser.parse_args()
    output = args.output or args.input_csv.with_name(
        f"{args.input_csv.stem}_buffer_{args.radius_km:g}km.csv"
    )
    if output.suffix.lower() != ".csv":
        parser.error("--output deve avere estensione .csv")
    if output.resolve() == args.input_csv.resolve():
        parser.error("Il file di output deve essere diverso dal CSV di input.")
    try:
        points, geojson, metadata = _build_buffer(args.input_csv, args.radius_km, args.spacing_km)
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=FIELDS)
            writer.writeheader()
            writer.writerows(points)
        for path, data in [(output.with_suffix(".geojson"), geojson),
                           (output.with_suffix(".metadata.json"), metadata)]:
            path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    except (ValueError, OSError) as exc:
        parser.error(str(exc))
    print(f"Creati {len(points)} punti: {output}")
    print(f"Distanza media della traccia: {metadata['mean_track_spacing_km']:.6f} km")
    print(f"Geometria dell'area: {output.with_suffix('.geojson')}")
    print(f"Statistiche: {output.with_suffix('.metadata.json')}")


if __name__ == "__main__":
    main()
