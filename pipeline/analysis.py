"""Cleaning and derived series (pure pandas; also runs from a saved CSV)."""

from __future__ import annotations

import pandas as pd

CSV_COLUMNS = [
    "aoi", "month", "n_days", "days_in_month", "area_km2", "coverage",
    "mean_valid_nights", "quality", "mean_radiance", "sum_of_lights",
    "mean_radiance_clean", "yoy_pct", "rolling12_mean", "index_2019_100",
]


def flag_quality(df: pd.DataFrame, min_coverage: float) -> pd.DataFrame:
    """Months below `min_coverage` stay in the data but are flagged and
    left out of the clean series."""
    df["quality"] = "ok"
    df.loc[df["coverage"].fillna(0) < min_coverage, "quality"] = "low_coverage"
    df.loc[df["mean_radiance"].isna(), "quality"] = "no_data"
    return df


def tidy(raw: pd.DataFrame, areas: dict, min_coverage: float, base_year: int = 2019) -> pd.DataFrame:
    df = pd.DataFrame(
        {
            "aoi": raw["aoi"],
            "month": raw["month"],
            "n_days": raw["n_days"].astype(int),
            "mean_radiance": raw.get("ntl_mean"),
            "sum_of_lights": raw.get("ntl_sum"),
            "coverage": raw.get("valid_mean"),
            "mean_valid_nights": raw.get("nights_mean"),
        }
    )
    m = pd.to_datetime(df["month"])
    df["days_in_month"] = m.dt.days_in_month
    df["area_km2"] = df["aoi"].map(areas)
    return add_derived(flag_quality(df, min_coverage), base_year)


def add_derived(df: pd.DataFrame, base_year: int = 2019) -> pd.DataFrame:
    df = df.sort_values(["aoi", "month"]).reset_index(drop=True)
    df["date"] = pd.to_datetime(df["month"])
    df["mean_radiance_clean"] = df["mean_radiance"].where(df["quality"] == "ok")
    out = []
    for _, g in df.groupby("aoi", sort=False):
        g = g.set_index("date").asfreq("MS")
        g["aoi"] = g["aoi"].ffill().bfill()
        clean = g["mean_radiance_clean"]
        # Year-over-year: same calendar month, so seasonality (snow, dust,
        # long summer nights) largely cancels out.
        g["yoy_pct"] = (clean / clean.shift(12) - 1) * 100
        # Trailing 12-month mean, needs >= 9 clean months in the window.
        g["rolling12_mean"] = clean.rolling(12, min_periods=9).mean()
        base = clean.loc[str(base_year)].mean()
        # Column name kept as index_2019_100 for a stable CSV schema.
        g["index_2019_100"] = g["rolling12_mean"] / base * 100
        out.append(g.reset_index())
    df = pd.concat(out, ignore_index=True)
    df["month"] = df["date"].dt.strftime("%Y-%m")
    # Months with no satellite data at all (e.g. sensor outages) appear as rows.
    df["quality"] = df["quality"].fillna("no_data")
    df["n_days"] = df["n_days"].fillna(0).astype(int)
    df["days_in_month"] = df["date"].dt.days_in_month
    df["area_km2"] = df.groupby("aoi")["area_km2"].transform(lambda s: s.ffill().bfill())
    return df


def from_csv(path: str, min_coverage: float, base_year: int = 2019) -> pd.DataFrame:
    df = pd.read_csv(path)
    return add_derived(flag_quality(df, min_coverage), base_year)


def write_csv(df: pd.DataFrame, path: str) -> None:
    """Full precision on disk (float repr round-trips exactly), so anything
    recomputed from this file matches the original run. Round only for display."""
    df[CSV_COLUMNS].to_csv(path, index=False)
