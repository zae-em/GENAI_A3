import pytest

from eval.metrics import agreement, detection, latency
from eval.stats import bootstrap, main_study_size, mcnemar, paired_difference


def test_detection_handles_false_positive_and_false_negative():
    result = detection([True, True, False, False], [True, False, True, False])
    assert result["precision"] == result["recall"] == result["f1"] == 0.5

def test_bootstrap_reproducible_pairing_and_bounds():
    assert bootstrap([0, 1, 2]) == bootstrap([0, 1, 2])
    assert paired_difference([0, 0], [1, 1])["ci95"] == [1, 1]
    assert bootstrap([])["mean"] is None

def test_latency_not_rounded_or_inferred():
    assert latency([10, 20, 30])["median_ms"] == 20
    assert latency([])["p95_ms"] is None

def test_kappa_and_exploratory_mcnemar_known_cases():
    assert agreement(["a", "b", "a", "b"], ["a", "b", "a", "b"])["kappa"] == 1
    assert agreement(["a", "a"], ["a", "a"])["kappa"] is None
    assert mcnemar([False] * 5, [True] * 5)["p_exact_two_sided"] == 0.0625

def test_sample_size_requires_prior_delta_and_independent_scenarios():
    with pytest.raises(ValueError):
        main_study_size([0.1, 0.2], None)
    with pytest.raises(ValueError):
        main_study_size([0.1], 0.1)
    result = main_study_size([0, 0.1, 0.2], 0.1)
    assert result["sd_upper"] >= result["sd"]
