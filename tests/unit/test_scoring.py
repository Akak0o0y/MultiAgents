"""Unit tests for task complexity scoring and tier classification."""

import pytest

from cagent.graph.nodes import calculate_complexity_score
from cagent.graph.state import ComplexityTier


def test_complexity_score_tier1_flash() -> None:
    """Test low complexity tasks route to Tier 1 Flash."""
    # Low dep, low logic, low schema, low security
    score, tier = calculate_complexity_score(
        c_dep=0.1,
        c_logic=0.2,
        c_schema=0.1,
        c_security=0.0,
    )
    # 0.20*0.1 + 0.35*0.2 + 0.25*0.1 + 0.20*0 = 0.02 + 0.07 + 0.025 + 0 = 0.115
    assert score == 0.115
    assert tier == ComplexityTier.TIER_1_FLASH.value


def test_complexity_score_tier2_sonnet() -> None:
    """Test medium complexity tasks route to Tier 2 Sonnet."""
    score, tier = calculate_complexity_score(
        c_dep=0.5,
        c_logic=0.6,
        c_schema=0.4,
        c_security=0.3,
    )
    # 0.2*0.5 + 0.35*0.6 + 0.25*0.4 + 0.2*0.3 = 0.1 + 0.21 + 0.1 + 0.06 = 0.47
    assert score == 0.47
    assert tier == ComplexityTier.TIER_2_SONNET.value


def test_complexity_score_tier3_reasoning() -> None:
    """Test high complexity / algorithmic tasks route to Tier 3 Reasoning."""
    score, tier = calculate_complexity_score(
        c_dep=0.9,
        c_logic=0.95,
        c_schema=0.8,
        c_security=0.85,
    )
    # 0.2*0.9 + 0.35*0.95 + 0.25*0.8 + 0.2*0.85 = 0.18 + 0.3325 + 0.2 + 0.17 = 0.8825
    assert score == 0.8825
    assert tier == ComplexityTier.TIER_3_REASONING.value


def test_complexity_score_boundary_conditions() -> None:
    """Test values clamped between 0 and 1."""
    score_min, tier_min = calculate_complexity_score(-0.5, -1.0, 0.0, 0.0)
    assert score_min == 0.0
    assert tier_min == ComplexityTier.TIER_1_FLASH.value

    score_max, tier_max = calculate_complexity_score(1.5, 2.0, 1.0, 1.0)
    assert score_max == 1.0
    assert tier_max == ComplexityTier.TIER_3_REASONING.value


def test_custom_weights() -> None:
    """Test custom weighting parameters."""
    custom_w = {
        "w_dep": 0.50,
        "w_logic": 0.50,
        "w_schema": 0.0,
        "w_security": 0.0,
    }
    score, _ = calculate_complexity_score(0.8, 0.4, 1.0, 1.0, weights=custom_w)
    # 0.5*0.8 + 0.5*0.4 = 0.4 + 0.2 = 0.6
    assert score == 0.6
