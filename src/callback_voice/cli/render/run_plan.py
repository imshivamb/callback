from rich.text import Text

from callback_voice.core.runner.estimate_cost import CostEstimate


def run_plan(estimate: CostEstimate, llm_name: str, judge_name: str | None, mode: str) -> Text:
    """The pre-run line: how many calls, how long at most, which LLM calls, what it may cost."""
    uses = []
    if estimate.phone_calls:
        uses.append(f"phone ×{estimate.phone_calls} ≤ ${estimate.phone_usd:.2f}")
    if estimate.llm_calls:
        uses.append(f"caller LLM ({llm_name}) ×{estimate.llm_calls}")
    if estimate.judge_calls:
        uses.append(f"judge ({judge_name}) ×{estimate.judge_calls}")
    if not uses:
        cost = "no LLM calls"
    elif estimate.phone_calls and estimate.usd > 0:
        cost = f"{', '.join(uses)} · {_spend(estimate)} in all"
    elif estimate.usd > 0:
        cost = f"{', '.join(uses)} {_spend(estimate)}"
    else:
        cost = f"{', '.join(uses)} · $0 (free tier)"
    return Text.assemble(
        ("PLAN  ", "muted"),
        (f"{estimate.calls} call(s)", "bold"),
        (f" · up to {estimate.max_minutes:g} min · {cost} · caller {mode}", "muted"),
    )


def _spend(estimate: CostEstimate) -> str:
    """Typical spend, with the upper bound the cost cap is checked against."""
    if estimate.typical_usd >= estimate.usd:
        return f"≈ ${estimate.usd:.2f}"
    return f"≈ ${estimate.typical_usd:.2f} (at most ${estimate.usd:.2f})"
