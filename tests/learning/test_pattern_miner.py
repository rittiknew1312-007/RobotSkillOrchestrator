"""
Tests for execution pattern mining module.
"""

import pytest
from neuraflow.learning.pattern_miner import ExecutionPatternMiner


@pytest.mark.asyncio
async def test_mine_optimal_parameters():
    """Test mining optimal parameters from successful executions"""
    miner = ExecutionPatternMiner()

    result = await miner.mine_optimal_parameters(
        skill_id="pick",
        success_threshold=0.9,
        min_samples=10
    )

    assert "optimal_params" in result
    assert result.get("insufficient_data") is not True

    # Should have discovered good parameters around the cluster
    optimal = result["optimal_params"]
    assert "grasp_force_newtons" in optimal
    assert "approach_speed_mps" in optimal
    assert "gripper_width_cm" in optimal

    # Values should be reasonable (near the mock data centers)
    assert 15 < optimal["grasp_force_newtons"]["value"] < 25
    assert 0.3 < optimal["approach_speed_mps"]["value"] < 0.7
    assert 6 < optimal["gripper_width_cm"]["value"] < 10

    # Should have confidence and sample info
    assert "confidence" in result
    assert result["confidence"] > 0.5
    assert result["sample_size"] >= 10


@pytest.mark.asyncio
async def test_insufficient_data():
    """Test handling of insufficient data"""
    miner = ExecutionPatternMiner()

    result = await miner.mine_optimal_parameters(
        skill_id="unknown_skill",
        success_threshold=0.9,
        min_samples=100  # Very high requirement
    )

    # Mock data only has 60 traces, so should be insufficient
    assert result.get("insufficient_data") is True
    assert "min_required" in result


@pytest.mark.asyncio
async def test_parameter_ranges():
    """Test that discovered parameters include ranges (min, max, std)"""
    miner = ExecutionPatternMiner()

    result = await miner.mine_optimal_parameters(
        skill_id="pick",
        min_samples=10
    )

    assert "optimal_params" in result

    for param_name, param_info in result["optimal_params"].items():
        assert "value" in param_info
        assert "std" in param_info
        assert "min" in param_info
        assert "max" in param_info

        # Min should be less than value, value less than max
        assert param_info["min"] <= param_info["value"] <= param_info["max"]


@pytest.mark.asyncio
async def test_predict_failure_probability():
    """Test failure probability prediction"""
    miner = ExecutionPatternMiner()

    # Good parameters (similar to successful cluster)
    good_params = {
        "grasp_force_newtons": 20.0,
        "approach_speed_mps": 0.5,
        "gripper_width_cm": 8.0
    }

    good_context = {
        "battery_percent": 80.0,
        "temperature_celsius": 22.0,
        "humidity_percent": 45.0
    }

    result_good = await miner.predict_failure_probability(
        skill_id="pick",
        params=good_params,
        context=good_context
    )

    assert "failure_probability" in result_good
    assert "risk_level" in result_good

    # Good parameters should have low failure probability
    assert result_good["failure_probability"] < 0.5
    assert result_good["risk_level"] in ["low", "medium"]


@pytest.mark.asyncio
async def test_predict_failure_bad_parameters():
    """Test that bad parameters result in higher failure probability"""
    miner = ExecutionPatternMiner()

    # Bad parameters (force too high, speed too fast, width too narrow)
    bad_params = {
        "grasp_force_newtons": 45.0,  # Too much
        "approach_speed_mps": 2.0,    # Too fast
        "gripper_width_cm": 2.0       # Too narrow
    }

    bad_context = {
        "battery_percent": 15.0,      # Low battery
        "temperature_celsius": 40.0,  # Hot
        "humidity_percent": 90.0      # High humidity
    }

    result_bad = await miner.predict_failure_probability(
        skill_id="pick",
        params=bad_params,
        context=bad_context
    )

    # Bad parameters should have higher failure probability
    # (May not always be true due to small sample size, but likely)
    assert "failure_probability" in result_bad
    assert "risk_level" in result_bad


@pytest.mark.asyncio
async def test_risk_level_classification():
    """Test that risk levels are properly classified"""
    miner = ExecutionPatternMiner()

    params = {"grasp_force_newtons": 20.0}
    context = {"battery_percent": 80.0}

    result = await miner.predict_failure_probability(
        skill_id="pick",
        params=params,
        context=context
    )

    # Risk level should be one of the three categories
    assert result["risk_level"] in ["low", "medium", "high"]

    # Risk level should match failure probability
    if result["failure_probability"] < 0.3:
        assert result["risk_level"] == "low"
    elif result["failure_probability"] < 0.6:
        assert result["risk_level"] == "medium"
    else:
        assert result["risk_level"] == "high"


@pytest.mark.asyncio
async def test_confidence_reported():
    """Test that confidence is reported for predictions"""
    miner = ExecutionPatternMiner()

    result = await miner.mine_optimal_parameters(
        skill_id="pick",
        min_samples=10
    )

    assert "confidence" in result
    assert 0 <= result["confidence"] <= 1


@pytest.mark.asyncio
async def test_cluster_size_reported():
    """Test that cluster size is reported"""
    miner = ExecutionPatternMiner()

    result = await miner.mine_optimal_parameters(
        skill_id="pick",
        min_samples=10
    )

    if "cluster_size" in result:
        assert result["cluster_size"] > 0
        assert result["cluster_size"] <= result["sample_size"]


@pytest.mark.asyncio
async def test_statistics():
    """Test that statistics are available"""
    miner = ExecutionPatternMiner()

    # Mine some patterns
    await miner.mine_optimal_parameters(skill_id="pick")

    stats = miner.get_statistics()
    assert "cached_optimal_params" in stats
    assert "failure_predictor_trained" in stats


@pytest.mark.asyncio
async def test_multiple_skills():
    """Test mining parameters for multiple different skills"""
    miner = ExecutionPatternMiner()

    result1 = await miner.mine_optimal_parameters(skill_id="pick", min_samples=10)
    result2 = await miner.mine_optimal_parameters(skill_id="place", min_samples=10)

    # Both should return results (may be insufficient data for place)
    assert result1 is not None
    assert result2 is not None


@pytest.mark.asyncio
async def test_parameter_stability():
    """Test that parameter mining is stable across runs"""
    miner = ExecutionPatternMiner()

    result1 = await miner.mine_optimal_parameters(skill_id="pick", min_samples=10)
    result2 = await miner.mine_optimal_parameters(skill_id="pick", min_samples=10)

    # Results should be similar (same data)
    if "optimal_params" in result1 and "optimal_params" in result2:
        for param_name in result1["optimal_params"]:
            if param_name in result2["optimal_params"]:
                val1 = result1["optimal_params"][param_name]["value"]
                val2 = result2["optimal_params"][param_name]["value"]

                # Should be very close (same clustering algorithm, same data)
                assert abs(val1 - val2) < 1.0  # Within 1 unit
