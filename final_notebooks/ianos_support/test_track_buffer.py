"""Run with: python -m unittest discover -s final_notebooks/ianos_support -v"""

import csv
import math
import tempfile
import unittest
from pathlib import Path

from shapely.geometry import Point, shape

from track_buffer import GEOD, _build_buffer, generate_buffer_points, read_track


class TrackBufferTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name) / "track.csv"

    def write_track(self, positions):
        with self.path.open("w", newline="", encoding="utf-8") as handle:
            writer = csv.writer(handle)
            writer.writerow(["datetime_utc", "longitude", "latitude"])
            writer.writerows(positions)

    def test_single_center_radius_and_uniform_spacing(self):
        self.write_track([("2020-09-15T00:00:00Z", 18, 35)])
        points, area, stats = _build_buffer(self.path, 200, 5)
        self.assertTrue(shape(area["features"][0]["geometry"]).is_valid)
        gaps = []
        for p, following in zip(points, points[1:] + points[:1]):
            distance = GEOD.inv(18, 35, p["longitude"], p["latitude"])[2]
            self.assertLess(abs(distance - 200000), 5)
            gaps.append(GEOD.inv(p["longitude"], p["latitude"],
                                 following["longitude"], following["latitude"])[2])
        self.assertLess(max(gaps) - min(gaps), 0.1)
        self.assertLessEqual(max(gaps), 5000)
        self.assertEqual(stats["polygon_count"], 1)

    def test_temporal_order_and_stationary_observations(self):
        self.write_track([
            ("2020-09-15T00:10:00Z", 18.2, 35),
            ("2020-09-15T00:00:00Z", 18, 35),
            ("2020-09-15T00:05:00Z", 18, 35),
        ])
        _, _, stats = _build_buffer(self.path, 200, None)
        expected = GEOD.inv(18, 35, 18.2, 35)[2] / 2000
        self.assertAlmostEqual(stats["mean_track_spacing_km"], expected)
        self.assertEqual(stats["unique_center_count"], 2)

    def test_disconnected_buffers_do_not_join_distant_centers(self):
        self.write_track([
            ("2020-09-15T00:00:00Z", 10, 35),
            ("2020-09-15T00:05:00Z", 25, 35),
        ])
        points, _, stats = _build_buffer(self.path, 200, 10)
        self.assertEqual(stats["polygon_count"], 2)
        self.assertEqual({p["polygon_id"] for p in points}, {0, 1})

    def test_holes_are_preserved(self):
        positions = []
        for index in range(12):
            lon, lat, _ = GEOD.fwd(18, 35, index * 30, 300000)
            positions.append((f"2020-09-15T00:{index:02d}:00Z", lon, lat))
        self.write_track(positions)
        points, area, _ = _build_buffer(self.path, 150, 10)
        self.assertTrue(any(p["is_hole"] for p in points))
        self.assertFalse(shape(area["features"][0]["geometry"]).covers(Point(18, 35)))

    def test_stationary_track_needs_explicit_spacing(self):
        self.write_track([("2020-09-15T00:00:00Z", 18, 35)] * 2)
        with self.assertRaisesRegex(ValueError, "spacing_km"):
            generate_buffer_points(self.path)
        self.assertGreater(len(generate_buffer_points(self.path, spacing_km=5)), 0)

    def test_invalid_inputs(self):
        for row in [
            ("2020-09-15T00:00:00Z", math.nan, 35),
            ("2020-09-15T00:00:00Z", 18, 95),
            ("2020-09-15T00:00:00", 18, 35),
            ("not-a-date", 18, 35),
        ]:
            with self.subTest(row=row):
                self.write_track([row])
                with self.assertRaises(ValueError):
                    generate_buffer_points(self.path, spacing_km=5)
        self.path.write_text("x,y\n1,2\n", encoding="utf-8")
        with self.assertRaises(ValueError):
            read_track(self.path)
        self.write_track([])
        with self.assertRaises(ValueError):
            read_track(self.path)
        self.write_track([("2020-09-15T00:00:00Z", 18, 35)])
        for kwargs in [{"radius_km": -1}, {"spacing_km": 0}, {"spacing_km": math.inf}]:
            with self.subTest(kwargs=kwargs), self.assertRaises(ValueError):
                generate_buffer_points(self.path, **kwargs)

    def test_antimeridian_is_rejected(self):
        self.write_track([("2020-09-15T00:00:00Z", 179.5, 35)])
        with self.assertRaisesRegex(ValueError, "antimeridiano"):
            generate_buffer_points(self.path, spacing_km=5)

    def test_ianos_boundary_distance_and_coverage(self):
        path = Path(__file__).with_name("ianos.csv")
        track = read_track(path)
        points, area, stats = _build_buffer(path, 200, None)
        polygons = [shape(feature["geometry"]) for feature in area["features"]]
        self.assertTrue(all(poly.is_valid for poly in polygons))
        self.assertTrue(all(any(poly.covers(Point(lon, lat)) for poly in polygons)
                            for _, lon, lat in track))
        lons, lats = [p[1] for p in track], [p[2] for p in track]
        for p in points:
            distances = GEOD.inv(
                [p["longitude"]] * len(track), [p["latitude"]] * len(track), lons, lats
            )[2]
            self.assertLess(abs(min(distances) - 200000), 10)
        self.assertEqual(len(points), stats["boundary_point_count"])


if __name__ == "__main__":
    unittest.main()
