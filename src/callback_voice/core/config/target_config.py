import os
from abc import abstractmethod
from typing import Annotated, Literal

from pydantic import Field

from callback_voice.core.models.strict_model import StrictModel


class WebSocketTarget(StrictModel):
    """An agent that speaks raw PCM16 mono over a WebSocket (see docs/transports.md)."""

    transport: Literal["websocket"] = "websocket"
    url: str = Field(pattern=r"^wss?://")
    sample_rate: int = Field(default=16_000, ge=8_000, le=48_000)
    headers_env: dict[str, str] = Field(
        default_factory=dict,
        description="Header name -> environment variable holding its value",
    )


class LiveKitTarget(StrictModel):
    """An agent that joins a LiveKit room (self-hosted open-source server works)."""

    transport: Literal["livekit"] = "livekit"
    url: str = Field(pattern=r"^wss?://")
    room_prefix: str = "callback"
    agent_identity: str | None = None
    agent_name: str | None = Field(
        default=None,
        description="Agent to dispatch into each room; needed when the worker uses explicit dispatch",
    )
    api_key_env: str = "LIVEKIT_API_KEY"
    api_secret_env: str = "LIVEKIT_API_SECRET"


class PhoneTarget(StrictModel):
    """An agent behind a real phone number, through any phone provider. Opt-in: costs
    money per minute. Each provider's target subclasses this and adds its credentials;
    the warning, cost estimate and one-call-at-a-time rule apply to every one."""

    to_number: str = Field(pattern=r"^\+[1-9]\d{6,14}$")
    from_number: str = Field(pattern=r"^\+[1-9]\d{6,14}$")
    public_url: str = Field(
        pattern=r"^https://",
        description="Public HTTPS base URL that tunnels to Callback's media-stream server",
    )
    listen_port: int = Field(default=8766, ge=1, le=65535)
    usd_per_minute: float = Field(ge=0, description="For the cost estimate; check your rates")

    @abstractmethod
    def credential_envs(self) -> tuple[str, ...]:
        """Environment variables that must be set before any call."""


class TwilioTarget(PhoneTarget):
    """An agent behind a real phone number, called through Twilio.

    Signs in with an API key and secret when the key is set (what Twilio recommends:
    a key can be revoked alone), otherwise with the account's auth token.
    """

    transport: Literal["twilio"] = "twilio"
    account_sid_env: str = "TWILIO_ACCOUNT_SID"
    api_key_env: str = "TWILIO_API_KEY"
    api_secret_env: str = "TWILIO_API_SECRET"
    auth_token_env: str = "TWILIO_AUTH_TOKEN"
    usd_per_minute: float = Field(default=0.014, ge=0)

    def credential_envs(self) -> tuple[str, ...]:
        if os.environ.get(self.api_key_env):
            return (self.account_sid_env, self.api_key_env, self.api_secret_env)
        return (self.account_sid_env, self.auth_token_env)


type TargetConfig = Annotated[
    WebSocketTarget | LiveKitTarget | TwilioTarget, Field(discriminator="transport")
]
