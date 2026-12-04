"""Run: python -m unittest discover -s final_notebooks/ianos_support -p test_medicane_rmw.py"""
import unittest
import tempfile
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from medicane_rmw import (load_sebastianelli_rmw, medicane_radius,
                          attach_sebastianelli_rmw, prepare_track)
from hurricane_track_matchup import thin_track, track_grid_matchup, profiles_to_xarray
from update_ianos_radii import update_ianos_csv


class ObservedRMWTests(unittest.TestCase):
    def test_table2_transcription(self):
        obs = load_sebastianelli_rmw()
        self.assertEqual(len(obs), 44)
        self.assertEqual(obs.storm.nunique(), 10)
        self.assertEqual(obs.nearly_symmetric_reported.sum(), 26)
        np.testing.assert_allclose([obs.rmw_km.min(), obs.rmw_km.max()], [38.10, 211.75])
        np.testing.assert_allclose(load_sebastianelli_rmw("Ianos").rmw_km, [78.07, 74.50, 56.16])
        np.testing.assert_allclose(load_sebastianelli_rmw("Apollo").rmw_km,
                                  [111.64,108.25,121.56,74.22,64.07,72.74,62.23,73.84,47.54])
        self.assertEqual(len(load_sebastianelli_rmw("Ianos", "mature")), 2)
        self.assertEqual(len(load_sebastianelli_rmw("Ianos", "tlc")), 1)
        with self.assertRaises(ValueError):
            load_sebastianelli_rmw("Helios")

    def test_scalar_scenarios_and_invalid_values(self):
        r = medicane_radius(56.16, 3).iloc[0]
        np.testing.assert_allclose(r[["radius_2rmw_km", "radius_km", "radius_5rmw_km"]],
                                  [112.32, 168.48, 280.80])
        self.assertTrue(medicane_radius([np.nan]).radius_km.isna().all())
        for value in (0, -1, np.inf):
            with self.assertRaises(ValueError):
                medicane_radius(value)
        for k in (0, -1, np.inf, np.nan, [2,3]):
            with self.assertRaises(ValueError):
                medicane_radius(50, k)

    def test_observations_midpoint_and_no_extrapolation(self):
        obs = load_sebastianelli_rmw("Ianos")
        midpoint = obs.time.iloc[0] + (obs.time.iloc[1] - obs.time.iloc[0]) / 2
        t = pd.DataFrame({"time": [obs.time.iloc[-1] + pd.Timedelta(seconds=1),
                                   midpoint, obs.time.iloc[0],
                                   obs.time.iloc[0] - pd.Timedelta(seconds=1)]}, index=[8,4,9,2])
        out = attach_sebastianelli_rmw(t, "ianos")
        self.assertEqual(out.index.tolist(), [8,4,9,2])
        self.assertEqual(out.rmw_method.tolist(), ["missing","interpolated","observed","missing"])
        self.assertAlmostEqual(out.loc[4,"rmw_km"], (78.07+74.50)/2)
        self.assertEqual(out.loc[4,"rmw_time_left"], obs.time.iloc[0])
        self.assertEqual(out.loc[4,"rmw_time_right"], obs.time.iloc[1])
        self.assertTrue(out.loc[[8,2],"radius_km"].isna().all())

    def test_gap_and_phase_policy(self):
        t = pd.DataFrame({"time": ["2020-09-17T05:00Z"]})
        self.assertTrue(attach_sebastianelli_rmw(t,"Ianos", max_rmw_gap_hours=12).rmw_km.isna().all())
        self.assertTrue(attach_sebastianelli_rmw(t,"Ianos",phase="tlc").rmw_km.isna().all())
        self.assertTrue(attach_sebastianelli_rmw(t,"Ianos",phase="mature").rmw_km.notna().all())
        # Rolf's 49-hour gap is not silently interpolated with the 36 h policy.
        t = pd.DataFrame({"time": ["2011-11-07T12:00Z"]})
        self.assertTrue(attach_sebastianelli_rmw(t,"Rolf").rmw_km.isna().all())

    def test_timezone_normalization(self):
        t = pd.DataFrame({"time": ["2020-09-16T10:13:00+02:00"]})
        out = attach_sebastianelli_rmw(t, "Ianos")
        self.assertEqual(out.rmw_method.iloc[0], "observed")
        self.assertEqual(out.rmw_km.iloc[0],78.07)

    def test_csv_update_preserves_coordinates_and_is_repeatable(self):
        original = ("datetime_utc,longitude,latitude,custom\n"
                    "2020-09-16T08:10:00Z,18.000,36.1000,a\n"
                    "2020-09-16T08:15:00Z,18.001,36.1001,b\n"
                    "2020-09-16T08:20:00Z,18.002,36.1002,c\n")
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"ianos.csv"
            path.write_text(original,encoding="utf-8")
            before = pd.read_csv(path,dtype=str,keep_default_na=False)
            result = update_ianos_csv(path)
            self.assertTrue(pd.isna(result.R_km.iloc[0]))
            self.assertEqual(result.rmw_method.tolist(),["missing","interpolated","interpolated"])
            data = pd.read_csv(path,dtype=str,keep_default_na=False)
            pd.testing.assert_frame_equal(before,data[before.columns])
            once = path.read_bytes()
            update_ianos_csv(path)
            self.assertEqual(path.read_bytes(),once)
            np.testing.assert_allclose(result.R_km.iloc[1:],3*result.rmw_km.iloc[1:])


class MatchupTests(unittest.TestCase):
    def setUp(self):
        self.track = pd.DataFrame({"time":pd.date_range("2020-09-16",periods=3,freq="D"),
                                   "lat":[36.]*3,"lon":[18.]*3,"rmw_km":[40.]*3})

    def test_provided_rmw_pressure_independence(self):
        tr = self.track.assign(pressure=[980.,1010.,1020.],radius_km=999.)
        kept,_ = thin_track(tr,verbose=False,rmw_factor=2)
        np.testing.assert_allclose(kept.radius_km,80)
        np.testing.assert_allclose(kept.rmw_km,40)
        with self.assertRaisesRegex(ValueError,"Provide rmw_km"):
            thin_track(tr.drop(columns="rmw_km"),verbose=False)
        with self.assertRaisesRegex(ValueError,"not both"):
            thin_track(tr,storm="Ianos",verbose=False)

    def test_daily_thinning_keeps_persistent_exposure(self):
        k,_ = thin_track(self.track,verbose=False)
        self.assertEqual(len(k),3)
        k,_ = thin_track(self.track,overlap_scope="all",verbose=False)
        self.assertEqual(len(k),1)
        same_day = self.track.copy()
        same_day.time = pd.date_range("2020-09-16",periods=3,freq="h")
        k,_ = thin_track(same_day,verbose=False)
        self.assertEqual(len(k),1)

    def test_track_interpolation_preserves_rmw(self):
        tr = self.track.iloc[:2].copy()
        tr.rmw_km = [40.,60.]
        p = prepare_track(tr,interp_minutes=720)
        np.testing.assert_allclose(p.rmw_km,[40.,50.,60.])
        self.assertEqual(p.is_interpolated.tolist(),[False,True,False])
        self.assertEqual(p.rmw_method.iloc[1],"interpolated")

    def test_missing_policy_is_explicit(self):
        tr = self.track.copy()
        tr.loc[1,"rmw_km"] = np.nan
        with self.assertRaises(ValueError):
            prepare_track(tr,missing_rmw="raise")
        with self.assertWarns(UserWarning):
            p = prepare_track(tr)
        self.assertEqual(len(p),2)
        with self.assertRaises(ValueError):
            prepare_track(tr.assign(rmw_km=np.nan))

    def test_grid_geometry_and_provenance(self):
        # Independent spherical cosine distances; high values outside disk
        # catch any incorrect radius, mask, or units in the full pipeline.
        lat,lon = np.arange(33.,39.01,.1),np.arange(14.,22.01,.1)
        ll,pp = np.meshgrid(lon,lat)
        distance = 6371*np.arccos(np.clip(np.sin(np.deg2rad(36))*np.sin(np.deg2rad(pp))+
            np.cos(np.deg2rad(36))*np.cos(np.deg2rad(pp))*np.cos(np.deg2rad(ll-18)),-1,1))
        vals = np.where(distance <= 120,7.,1000.)
        vals[30,40] = np.nan
        ds = xr.Dataset({"sst":(("time","lat","lon"),vals[None])},
                        coords={"time":[self.track.time.iloc[0]],"lat":lat,"lon":lon})
        tr = self.track.iloc[:1].assign(rmw_source="test observation")
        for overlap in (None,.3):
            profiles,_,_ = track_grid_matchup(tr,ds,target_overlap=overlap,verbose=False)
            self.assertAlmostEqual(profiles["mean"].iloc[0],7.)
            self.assertEqual(profiles.n_pixels.iloc[0],((distance<=120)&np.isfinite(vals)).sum())
            self.assertEqual(profiles.radius_km.iloc[0],120.)
            self.assertEqual(profiles.rmw_source.iloc[0],"test observation")
            x = profiles_to_xarray(profiles)
            self.assertEqual(x.rmw_factor.item(),3.)
            self.assertEqual(x.rmw_source.item(),"test observation")
        # A larger radius genuinely changes which pixels enter the mean.
        large,_,_ = track_grid_matchup(tr,ds,rmw_factor=5,verbose=False)
        self.assertGreater(large["mean"].iloc[0],7.)

    def test_event_rmw_flows_through_thinning(self):
        obs = load_sebastianelli_rmw("Ianos")
        tr = pd.DataFrame({"time":obs.time,"lat":36.,"lon":[17.,20.,23.]})
        out,_ = thin_track(tr,storm="Ianos",target_overlap=1,verbose=False)
        np.testing.assert_allclose(out.radius_km,[234.21,223.50,168.48])
        self.assertTrue((out.rmw_method == "observed").all())


if __name__ == "__main__":
    unittest.main()
