import math

import pandas as pd
import pytest

from analysis.metrics import (
    cagr,
    concentration,
    deflate,
    gini,
    growth_table,
    hhi,
    index_to_base,
    top_share,
    yoy_growth,
)


def test_hhi_single_actor_is_one():
    assert hhi([100]) == pytest.approx(1.0)


def test_hhi_equal_split():
    assert hhi([25, 25, 25, 25]) == pytest.approx(0.25)


def test_hhi_is_nan_for_empty_or_zero():
    assert math.isnan(hhi([]))
    assert math.isnan(hhi([0, 0]))


def test_gini_equal_distribution_is_zero():
    assert gini([10, 10, 10, 10]) == pytest.approx(0.0)


def test_gini_unequal_distribution_is_positive():
    assert gini([0, 0, 0, 100]) > 0.5


def test_top_share():
    assert top_share([10, 10, 10, 10], n=2) == pytest.approx(0.5)
    assert top_share([10, 10, 10, 10], n=10) == pytest.approx(1.0)


def test_concentration_report_contains_metrics():
    report = concentration([10, 20, 30, 40], top_n=2)
    assert report["n"] == 4
    assert report["total"] == 100
    assert report["top_2_share"] == pytest.approx(0.7)


def test_yoy_growth_and_index():
    series = pd.Series({2020: 100.0, 2021: 110.0, 2022: 121.0})
    growth = yoy_growth(series)
    assert growth.loc[2021] == pytest.approx(10.0)
    index = index_to_base(series)
    assert index.loc[2020] == pytest.approx(100.0)
    assert index.loc[2022] == pytest.approx(121.0)


def test_index_to_base_requires_known_year():
    series = pd.Series({2020: 100.0, 2021: 110.0})
    with pytest.raises(KeyError):
        index_to_base(series, base_year=2019)


def test_cagr():
    assert cagr(100.0, 121.0, 2) == pytest.approx(10.0)
    assert math.isnan(cagr(0.0, 100.0, 2))


def test_deflate_uses_cpi_and_drops_missing_years():
    series = pd.Series({2020: 100.0, 2021: 110.0, 2022: 121.0})
    cpi = {2020: 100.0, 2021: 110.0, 2022: 121.0}
    real = deflate(series, cpi, base_year=2020)
    assert real.loc[2020] == pytest.approx(100.0)
    assert real.loc[2021] == pytest.approx(100.0)
    assert real.name == "Amount_Real"


def test_growth_table():
    frame = pd.DataFrame(
        {
            "Fiscal_Year": [2020, 2021, 2021],
            "Amount_CAD": [100.0, 50.0, 60.0],
        }
    )
    table = growth_table(frame)
    assert list(table["Fiscal_Year"]) == [2020, 2021]
    assert table.loc[table["Fiscal_Year"] == 2021, "Amount_CAD"].iloc[0] == 110.0
    assert table.loc[table["Fiscal_Year"] == 2021, "YoY_Growth_Pct"].iloc[0] == pytest.approx(10.0)


def test_growth_table_honours_base_year():
    frame = pd.DataFrame(
        {"Fiscal_Year": [2020, 2021, 2022], "Amount_CAD": [100.0, 200.0, 300.0]}
    )
    table = growth_table(frame, base_year=2021)
    assert table.loc[table["Fiscal_Year"] == 2021, "Index"].iloc[0] == pytest.approx(100.0)
    assert table.loc[table["Fiscal_Year"] == 2022, "Index"].iloc[0] == pytest.approx(150.0)
