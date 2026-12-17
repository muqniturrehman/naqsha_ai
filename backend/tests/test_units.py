"""Unit-conversion tests.

All arithmetic is written out as comments next to the assertions so a
reviewer can check the expected value without a calculator.
"""
from __future__ import annotations

import pytest

from app.geometry.units import (
    PLOT_PRESETS,
    ft_in_to_ft,
    ft_to_ft_in,
    marla_to_sq_ft,
    sq_ft_to_marla,
)


class TestFtToFtIn:
    def test_whole_feet(self):
        # 12 ft = 12'-0"
        assert ft_to_ft_in(12.0) == "12'-0\""

    def test_half_foot(self):
        # 12.5 ft = 12 ft + 0.5*12 in = 12'-6"
        assert ft_to_ft_in(12.5) == "12'-6\""

    def test_zero(self):
        assert ft_to_ft_in(0.0) == "0'-0\""

    def test_rounds_up_at_boundary(self):
        # 12.9999 ft -> 12 ft + 11.9988 in -> rounds to 12 in -> carry -> 13'-0"
        assert ft_to_ft_in(12.9999) == "13'-0\""

    def test_quarter_foot(self):
        # 0.25 ft = 3 in -> 0'-3"
        assert ft_to_ft_in(0.25) == "0'-3\""

    def test_odd_inches(self):
        # 10 + 7/12 = 10.5833... ft -> 10'-7"
        assert ft_to_ft_in(10 + 7 / 12) == "10'-7\""


class TestFtInToFt:
    def test_plain_integer(self):
        assert ft_in_to_ft("12") == pytest.approx(12.0)

    def test_dash_separator(self):
        # 12 ft 6 in = 12.5 ft
        assert ft_in_to_ft("12-6") == pytest.approx(12.5)

    def test_prime_quote(self):
        # 12'-6" = 12.5 ft
        assert ft_in_to_ft("12'-6\"") == pytest.approx(12.5)

    def test_prime_only_no_inches(self):
        assert ft_in_to_ft("12'") == pytest.approx(12.0)

    def test_words(self):
        # "12 ft 6 in" -> 12.5 ft
        assert ft_in_to_ft("12 ft 6 in") == pytest.approx(12.5)

    def test_zero_inches_dash(self):
        # "12-0" -> 12 ft
        assert ft_in_to_ft("12-0") == pytest.approx(12.0)


class TestMarla:
    def test_default_marla_is_225(self):
        # 5 marla at 225 sq ft = 1125 sq ft
        assert marla_to_sq_ft(5) == pytest.approx(1125.0)

    def test_1125_sqft_is_5_marla(self):
        assert sq_ft_to_marla(1125.0) == pytest.approx(5.0)

    def test_societies_with_272_25(self):
        # Some DHA/Bahria blocks use 272.25 sq ft per marla.
        # 5 marla there = 1361.25 sq ft.
        assert marla_to_sq_ft(5, marla_size_sq_ft=272.25) == pytest.approx(1361.25)
        assert sq_ft_to_marla(1361.25, marla_size_sq_ft=272.25) == pytest.approx(5.0)


class TestPlotPresets:
    def test_5_marla_preset(self):
        p = PLOT_PRESETS["5_marla"]
        # 25 * 45 = 1125 = 5 * 225
        assert p["width_ft"] * p["depth_ft"] == pytest.approx(1125.0)
        assert p["marla"] == 5
