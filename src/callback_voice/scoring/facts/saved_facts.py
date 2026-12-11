from typing import Any

from callback_voice.core.models.expected_fact import ExpectedFact
from callback_voice.core.models.saved_fact import SavedFact


def saved_facts(
    specs: tuple[SavedFact, ...], observed: dict[str, Any]
) -> tuple[tuple[ExpectedFact, ...], list[str]]:
    """The facts the agent must have said, with their values taken from the saved state.

    Returns the facts, and one sentence per spec that could not be built because the
    state lacks the field or holds something unusable (never silently dropped).
    """
    facts: list[ExpectedFact] = []
    problems: list[str] = []
    for spec in specs:
        values = [observed.get(name) for name in spec.fields]
        missing = [n for n, v in zip(spec.fields, values, strict=True) if v is None]
        if missing:
            problems.append(f"saved state has no {' or '.join(missing)}")
            continue
        label = spec.label or f"saved {' and '.join(spec.fields)}"
        if spec.kind == "time":
            hour, minute = [*values, 0][:2]
            if not isinstance(hour, int) or not isinstance(minute, int):
                problems.append(f"saved {' and '.join(spec.fields)} is not a time: {values!r}")
                continue
            value = f"{hour % 12 or 12}:{minute:02d} {'PM' if hour >= 12 else 'AM'}"
            facts.append(ExpectedFact(kind="time", value=value, label=label, last=True))
        elif spec.kind == "count":
            if not isinstance(values[0], int):
                problems.append(f"saved {spec.fields[0]} is not a number: {values[0]!r}")
                continue
            facts.append(
                ExpectedFact(kind="count", value=str(values[0]), of=spec.of, label=label, last=True)
            )
        else:
            facts.append(ExpectedFact(kind=spec.kind, value=str(values[0]), label=label))
    return tuple(facts), problems
