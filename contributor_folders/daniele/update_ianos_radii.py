"""Append/refresh RMW and R in the 5-minute Ianos coordinate CSV.

Run from any directory: python update_ianos_radii.py [--factor 3]
Original columns, their text values, and row order are preserved. Missing
RMW outside Table 2 coverage is written as an empty numeric field.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import pandas as pd

try:
    from .medicane_rmw import attach_sebastianelli_rmw
except ImportError:
    from medicane_rmw import attach_sebastianelli_rmw


def update_ianos_csv(path, *, rmw_factor=3.0, phase="all", max_rmw_gap_hours=36.0):
    path = Path(path)
    # Read as strings to preserve original coordinate/time formatting.
    original = pd.read_csv(path, dtype=str, keep_default_na=False)
    required = ["datetime_utc", "longitude", "latitude"]
    if not set(required).issubset(original):
        raise ValueError(f"Expected coordinate columns: {required}")
    times = pd.to_datetime(original.datetime_utc, utc=True)
    if times.isna().any() or times.duplicated().any() or not times.is_monotonic_increasing:
        raise ValueError("Track times must be valid, unique and chronological")
    values = attach_sebastianelli_rmw(original, "Ianos", time_col="datetime_utc",
                                     phase=phase, max_rmw_gap_hours=max_rmw_gap_hours,
                                     rmw_factor=rmw_factor)
    result = original.copy()
    mapping = {"rmw_km":"rmw_km", "radius_km":"R_km", "rmw_factor":"rmw_factor",
               "radius_2rmw_km":"R_2rmw_km", "radius_5rmw_km":"R_5rmw_km",
               "rmw_method":"rmw_method", "rmw_source":"rmw_source",
               "rmw_time_left":"rmw_time_left", "rmw_time_right":"rmw_time_right"}
    for source, target in mapping.items():
        column = values[source]
        if source in ("rmw_time_left", "rmw_time_right"):
            column = pd.to_datetime(column).dt.strftime("%Y-%m-%dT%H:%M:%SZ")
        result[target] = column
    result["rmw_phase_filter"] = phase
    result["rmw_max_gap_hours"] = max_rmw_gap_hours
    pd.testing.assert_frame_equal(original[required], result[required])
    result.to_csv(path, index=False, na_rep="", float_format="%.8f")
    saved = pd.read_csv(path, dtype=str, keep_default_na=False)
    pd.testing.assert_frame_equal(original[required], saved[required])
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--track", type=Path, default=Path(__file__).with_name("ianos.csv"))
    parser.add_argument("--factor", type=float, default=3.0)
    parser.add_argument("--phase", choices=["all","symmetric","mature","tlc"], default="all")
    parser.add_argument("--max-gap-hours", type=float, default=36.0)
    args = parser.parse_args()
    out = update_ianos_csv(args.track, rmw_factor=args.factor, phase=args.phase,
                           max_rmw_gap_hours=args.max_gap_hours)
    print(f"Updated {args.track}: {len(out)} rows; R = {args.factor:g} RMW.")
    print(out.rmw_method.value_counts().to_string())
