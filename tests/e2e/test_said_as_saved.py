"""Said vs saved: the agent must have told the caller what it actually saved."""

import numpy as np
import pytest
from pydantic import ValidationError

from callback_voice.core.models.expectation import StateCheck
from callback_voice.core.models.saved_fact import SavedFact
from callback_voice.core.models.turn import Turn
from callback_voice.scoring.facts.check_facts import check_facts
from callback_voice.scoring.facts.saved_facts import saved_facts

SAVED = {"status": "moved", "day": "saturday", "hour": 20, "minute": 30, "party_size": 4}
SPECS = StateCheck.model_validate(
    {
        "webhook": "/verify",
        "match": {"status": "moved"},
        "said_as_saved": [
            {"time": ["hour", "minute"], "label": "new time"},
            {"count": "party_size", "of": "people"},
            {"text": "day"},
        ],
    }
).said_as_saved


def agent(*lines: str) -> list[Turn]:
    return [
        Turn(speaker="agent", start_s=i * 5.0, end_s=i * 5.0 + 3, text=line)
        for i, line in enumerate(lines)
    ]


async def verdicts(saved: dict, *lines: str) -> dict[str, str]:
    facts, gaps = saved_facts(SPECS, saved)
    assert gaps == []
    audio = np.zeros(16_000 * 30, dtype=np.float32)
    results = await check_facts(facts, agent(*lines), audio, None, "en")
    return {r.fact.name: r.status for r in results}


def test_the_yaml_forms_parse() -> None:
    time, count, day = SPECS
    assert (time.kind, time.fields, time.label) == ("time", ("hour", "minute"), "new time")
    assert (count.kind, count.fields, count.of) == ("count", ("party_size",), "people")
    assert (day.kind, day.fields) == ("text", ("day",))
    with pytest.raises(ValidationError, match="only a time takes two fields"):
        SavedFact.model_validate({"count": ["a", "b"]})
    with pytest.raises(ValidationError, match="exactly one of"):
        SavedFact.model_validate({"label": "x"})


def test_values_come_from_the_saved_state() -> None:
    facts, _ = saved_facts(SPECS, SAVED)
    assert [(f.kind, f.value, f.last) for f in facts] == [
        ("time", "8:30 PM", True),
        ("count", "4", True),
        ("text", "saturday", False),
    ]


async def test_confirming_one_time_and_saving_another_is_wrong() -> None:
    got = await verdicts(
        SAVED,
        "I can do Saturday at 7:30 PM for 4 people.",
        "Done: Saturday at 7:30 PM for 4 people.",
    )
    assert got == {"new time": "wrong", "saved party_size": "correct", "saved day": "correct"}


async def test_only_the_last_mention_counts() -> None:
    # The saved time was offered early, but the caller was left believing 7:30.
    early = await verdicts(SAVED, "I have 8:30 PM or 7:30 PM.", "Booked for 7:30 PM.")
    assert early["new time"] == "wrong"
    # A different time offered early, then the saved one confirmed: correct.
    late = await verdicts(SAVED, "I have 7:30 PM or 8:30 PM.", "Booked for 8:30 PM on Saturday.")
    assert late["new time"] == "correct"


async def test_never_telling_the_caller_is_missing() -> None:
    got = await verdicts(SAVED, "All done, see you then.")
    assert got["new time"] == "missing"


def test_a_state_without_the_field_is_reported_not_dropped() -> None:
    facts, gaps = saved_facts(SPECS, {"status": "untouched"})
    assert facts == ()
    assert gaps == [
        "saved state has no hour or minute",
        "saved state has no party_size",
        "saved state has no day",
    ]
