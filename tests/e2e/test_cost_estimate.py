"""The pre-run cost line: a typical figure from measured calls, and the upper bound."""

from callback_voice.cli.render.run_plan import run_plan
from callback_voice.core.models.scenario import Scenario
from callback_voice.core.runner.estimate_cost import estimate_cost

PERSONA = Scenario.model_validate(
    {
        "id": "p",
        "agent": "a",
        "caller": {"persona": "Priya", "goal": "move a booking", "voice": "female_us_1"},
    }
)


def test_typical_and_upper_bound_are_both_shown() -> None:
    plan = [(PERSONA, t) for t in (1, 2, 3)]
    est = estimate_cost(plan, 0.002, replaying=False, judge_usd_per_1k=None)
    # 3 calls x 3,600 tokens typical; 3 x 14 x 1,400 at most, which the cap checks.
    assert est.typical_usd == round(3 * 3.6 * 0.002, 4)
    assert est.usd == round(3 * 19.6 * 0.002, 4)
    line = run_plan(est, "gemini m", None, "record").plain
    assert "≈ $0.02 (at most $0.12)" in line, line


def test_replaying_costs_nothing() -> None:
    est = estimate_cost([(PERSONA, 1)], 0.002, replaying=True, judge_usd_per_1k=None)
    assert (est.usd, est.typical_usd) == (0, 0)
