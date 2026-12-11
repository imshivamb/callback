from dataclasses import dataclass

from callback_voice.core.models.call_event import CallEvent
from callback_voice.core.models.turn import Turn
from callback_voice.text.tokens import tokens


@dataclass(frozen=True, slots=True)
class Divergence:
    """The first place two sequences differ: 1-based position and both sides' text."""

    index: int
    original: str | None
    replayed: str | None


@dataclass(frozen=True, slots=True)
class Reproduction:
    lines_match: bool
    chaos_match: bool
    original_lines: list[str]
    replayed_lines: list[str]
    original_chaos: list[str]
    replayed_chaos: list[str]
    first_line_change: Divergence | None = None
    first_agent_change: Divergence | None = None
    """Where the agent's replies first differ, by words. Replay makes the caller exact,
    not the agent, so this says which side changed first."""

    @property
    def exact(self) -> bool:
        return self.lines_match and self.chaos_match


def compare_calls(
    original: list[CallEvent],
    replayed: list[CallEvent],
    original_turns: list[Turn] | None = None,
    replayed_turns: list[Turn] | None = None,
) -> Reproduction:
    """Did a replay reproduce the call: same caller lines, same chaos decisions?

    Chaos decisions are compared by what fired and what was said (phrase choices,
    which turns), not by absolute clock time, which follows the agent's own timing.
    The agent's replies (from the transcripts, or what the caller heard) are compared
    word by word to find where the agent first answered differently.
    """

    def lines(events: list[CallEvent]) -> list[str]:
        return [
            e.text or ""
            for e in events
            if e.kind == "caller_utterance" and e.data.get("tag") == "line"
        ]

    def chaos(events: list[CallEvent]) -> list[str]:
        acted = [
            f"{e.chaos_id}: {e.text}" for e in events if e.kind == "caller_utterance" and e.chaos_id
        ]
        return acted + sorted(f"{e.chaos_id}" for e in events if e.kind == "chaos")

    a, b = lines(original), lines(replayed)
    c, d = chaos(original), chaos(replayed)
    agent_a = _agent_replies(original, original_turns)
    agent_b = _agent_replies(replayed, replayed_turns)
    agent_change = (
        _first_difference(agent_a, agent_b, by_words=True) if agent_a and agent_b else None
    )
    return Reproduction(
        a == b, c == d, a, b, c, d, _first_difference(a, b, by_words=False), agent_change
    )


def _agent_replies(events: list[CallEvent], turns: list[Turn] | None) -> list[str]:
    from_transcript = [t.text for t in turns or [] if t.speaker == "agent" and t.text.strip()]
    if from_transcript:
        return from_transcript
    return [e.text for e in events if e.kind == "agent_turn_end" and e.text]


def _first_difference(a: list[str], b: list[str], *, by_words: bool) -> Divergence | None:
    def same(x: str, y: str) -> bool:
        return tokens(x) == tokens(y) if by_words else x == y

    for i in range(max(len(a), len(b))):
        x = a[i] if i < len(a) else None
        y = b[i] if i < len(b) else None
        if x is None or y is None or not same(x, y):
            return Divergence(i + 1, x, y)
    return None
