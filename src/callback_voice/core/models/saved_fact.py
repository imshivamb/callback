from typing import Any, Literal

from pydantic import Field, model_validator

from callback_voice.core.models.strict_model import StrictModel

type SavedKind = Literal["time", "count", "code", "text"]
_KINDS = ("time", "count", "code", "text")


class SavedFact(StrictModel):
    """A field of the saved end state that the agent must have told the caller.

    Catches an agent that says one thing and saves another (confirms 7:30, saves 8:30).
    The expected words come from the state the webhook returned, not from the scenario,
    so it works when an AI caller picks the time in its own words. For a time or a count
    only the agent's *last* mention counts: that is what the caller was left believing.

    YAML forms: ``{time: [hour, minute]}`` (``minute`` optional, 24-hour ``hour``),
    ``{count: party_size, of: people}``, ``{code: ref}``, ``{text: day}``. Add ``label``
    to name it in results.
    """

    kind: SavedKind
    fields: tuple[str, ...] = Field(min_length=1, max_length=2)
    of: str = "people"
    label: str | None = None

    @model_validator(mode="before")
    @classmethod
    def _from_yaml(cls, data: Any) -> Any:
        if isinstance(data, dict) and "kind" not in data:
            kinds = [k for k in _KINDS if k in data]
            if len(kinds) != 1:
                raise ValueError(f"a saved fact needs exactly one of {', '.join(_KINDS)}")
            value = data[kinds[0]]
            fields = tuple(value) if isinstance(value, list | tuple) else (value,)
            rest = {k: v for k, v in data.items() if k != kinds[0]}
            return {"kind": kinds[0], "fields": fields, **rest}
        return data

    @model_validator(mode="after")
    def _two_fields_only_for_time(self) -> "SavedFact":
        if len(self.fields) == 2 and self.kind != "time":
            raise ValueError("only a time takes two fields ([hour, minute])")
        return self
