"""Replay comparison: which side of the call changed first."""

from callback_voice.core.models.call_event import CallEvent
from callback_voice.core.models.turn import Turn
from callback_voice.core.runner.compare_calls import Divergence, compare_calls


def line(t: float, text: str) -> CallEvent:
    return CallEvent(t_s=t, kind="caller_utterance", text=text, data={"tag": "line"})


def agent(*texts: str) -> list[Turn]:
    return [Turn(speaker="agent", start_s=i, end_s=i + 0.5, text=t) for i, t in enumerate(texts)]


def test_an_exact_replay_has_no_change() -> None:
    events = [line(1, "Hi."), line(5, "It is D X 7 Q 2.")]
    same = compare_calls(events, events, agent("Hello!", "Got it."), agent("hello", "Got it"))
    assert same.exact and same.first_line_change is None
    assert same.first_agent_change is None  # case and punctuation are not a change


def test_the_agent_mishearing_shows_as_the_first_change() -> None:
    original = [line(1, "Hi."), line(5, "It is D X 7 Q 2."), line(9, "Seven thirty.")]
    replayed = [line(1, "Hi."), line(5, "It is D X 7 Q 2."), line(9, "It is D X 7 Q 2.")]
    same = compare_calls(
        original,
        replayed,
        agent("Hello, how can I help?", "Which booking?", "Found DX7Q2. What time?"),
        agent("Hello, how can I help?", "Which booking?", "I couldn't find the X7Q2."),
    )
    assert not same.lines_match
    assert same.first_line_change == Divergence(3, "Seven thirty.", "It is D X 7 Q 2.")
    assert same.first_agent_change == Divergence(
        3, "Found DX7Q2. What time?", "I couldn't find the X7Q2."
    )


def test_a_shorter_replay_names_what_is_missing() -> None:
    same = compare_calls([line(1, "Hi."), line(4, "Bye.")], [line(1, "Hi.")])
    assert same.first_line_change == Divergence(2, "Bye.", None)
    assert same.first_agent_change is None  # no agent text on either side


def test_what_the_caller_heard_stands_in_for_a_transcript() -> None:
    heard = [CallEvent(t_s=2, kind="agent_turn_end", text="Hello there.")]
    other = [CallEvent(t_s=2, kind="agent_turn_end", text="Good evening.")]
    same = compare_calls(heard, other)
    assert same.first_agent_change == Divergence(1, "Hello there.", "Good evening.")
