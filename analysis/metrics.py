"""Concentration, growth and index metrics for funding analysis.

These are pure functions with no database dependency, so they can be tested
and reused by notebooks, reports and (later) the API/dashboard.

Conventions:

- ``NaN`` is returned when a metric is undefined (for example, an empty or
  all-zero series). It is never silently replaced with zero.
- Inputs may contain ``None``/``NaN``; those values are ignored.
- Monetary values are nominal unless a CPI mapping is passed to
  :func:`deflate`.
"""
from __future__ import annotations

import math
from collections.abc import Iterable, Mapping

import pandas as pd

__all__ = [
    "hhi",
    "gini",
    "top_share",
    "concentration",
    "yoy_growth",
    "index_to_base",
    "cagr",
    "deflate",
    "growth_table",
]


def _clean(values: Iterable[float | int | None]) -> list[float]:
    """Return finite floats, dropping ``None`` and non-numeric values."""
    out: list[float] = []
    for value in values:
        if value is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            continue
        if math.isnan(number) or math.isinf(number):
            continue
        out.append(number)
    return out


def hhi(values: Iterable[float | int | None]) -> float:
    """Herfindahl-Hirschman Index based on shares (0-1).

    ``1`` means a single actor holds everything; values approaching ``0``
    indicate a highly fragmented field.
    """
    vals = _clean(values)
    total = sum(vals)
    if total <= 0:
        return float("nan")
    return sum((value / total) ** 2 for value in vals)


def gini(values: Iterable[float | int | None]) -> float:
    """Gini coefficient of a non-negative distribution (0 = equal)."""
    vals = sorted(_clean(values))
    n = len(vals)
    total = sum(vals)
    if n == 0 or total <= 0:
        return float("nan")
    weighted = sum((index + 1) * value for index, value in enumerate(vals))
    return (2 * weighted) / (n * total) - (n + 1) / n


def top_share(values: Iterable[float | int | None], n: int = 10) -> float:
    """Share of the total held by the largest ``n`` values (0-1)."""
    vals = sorted(_clean(values), reverse=True)
    total = sum(vals)
    if total <= 0:
        return float("nan")
    return sum(vals[:n]) / total


def concentration(values: Iterable[float | int | None], top_n: int = 10) -> dict:
    """Return a small concentration report for a distribution."""
    vals = _clean(values)
    return {
        "n": len(vals),
        "total": round(sum(vals), 2),
        "hhi": hhi(vals),
        "gini": gini(vals),
        f"top_{top_n}_share": top_share(vals, top_n),
    }


def yoy_growth(series: pd.Series) -> pd.Series:
    """Year-over-year percentage growth for a year-indexed series."""
    ordered = series.dropna().sort_index()
    return (ordered.pct_change() * 100).rename("YoY_Growth_Pct")


def index_to_base(series: pd.Series, base_year: int | None = None) -> pd.Series:
    """Index a series to ``base_year = 100`` (defaults to its first year)."""
    ordered = series.dropna().sort_index()
    if ordered.empty:
        return ordered.astype(float)
    if base_year is None:
        base_year = ordered.index.min()
    if base_year not in ordered.index:
        raise KeyError(f"base year {base_year} is not in the series")
    base = ordered.loc[base_year]
    if base == 0:
        return ordered * float("nan")
    return (ordered / base * 100).rename("Index")


def cagr(first: float, last: float, periods: int) -> float:
    """Compound annual growth rate in percent, or ``NaN`` if undefined."""
    if periods <= 0 or first <= 0 or last < 0:
        return float("nan")
    return ((last / first) ** (1 / periods) - 1) * 100


def deflate(
    series: pd.Series,
    cpi: Mapping[int, float],
    base_year: int | None = None,
) -> pd.Series:
    """Convert nominal values to constant dollars using a CPI index.

    ``cpi`` maps year -> index value. Years missing from ``cpi`` are dropped
    rather than imputed, and the result is labelled ``*_Real``.
    """
    ordered = series.dropna().sort_index()
    if ordered.empty:
        return ordered.astype(float)
    available = [year for year in ordered.index if year in cpi]
    if not available:
        return pd.Series(dtype=float, name=f"{series.name or 'Amount'}_Real")
    if base_year is None:
        base_year = max(available)
    if base_year not in cpi:
        raise KeyError(f"base year {base_year} is not in the CPI mapping")
    base = cpi[base_year]
    values = {
        year: value * (base / cpi[year])
        for year, value in ordered.items()
        if year in cpi
    }
    return pd.Series(values, name=f"{series.name or 'Amount'}_Real").sort_index()


def growth_table(
    df: pd.DataFrame,
    year_col: str = "Fiscal_Year",
    value_col: str = "Amount_CAD",
    base_year: int | None = None,
) -> pd.DataFrame:
    """Return year, value, year-over-year growth and indexed value.

    ``base_year`` defaults to the first year in the data. Pass a stable year
    (for example 2000) when comparing snapshots or building figures.
    """
    if df.empty:
        return pd.DataFrame(
            columns=[year_col, value_col, "YoY_Growth_Pct", "Index"]
        )
    series = (
        df.groupby(year_col)[value_col].sum().sort_index().astype(float)
    )
    result = pd.DataFrame({value_col: series})
    result["YoY_Growth_Pct"] = yoy_growth(series)
    result["Index"] = index_to_base(series, base_year=base_year)
    return result.reset_index()
