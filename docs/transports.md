# Connecting Callback to your agent

A target in `callback.yaml` says how Callback reaches the agent under test. Callback
records both sides of every call where it joins the line, so latency and interruption
numbers include whatever the transport itself adds.

## WebSocket

```yaml
targets:
  my-agent:
    transport: websocket
    url: ws://127.0.0.1:8765
    sample_rate: 16000            # of the audio on the wire; 8000–48000
    headers_env: {Authorization: MY_AGENT_TOKEN}   # header -> env var holding its value
```

- **Audio:** binary messages, raw PCM16 little-endian mono at `sample_rate`, both ways.
  Callback sends 20 ms frames in real time; send yours at the pace they should be
  heard (an agent that dumps a whole reply at once cannot stop when interrupted).
- **Control:** text messages carrying JSON. Callback sends `{"type": "hangup"}` before
  closing and `{"type": "dtmf", "digits": "1"}` for keypad input (the tones are also
  played in the audio).
- **Call id:** the `X-Callback-Call-Id` request header, so the agent can tie its end
  state to the call for `expect.state` checks.
- **Ending:** the agent hangs up by closing the socket (code 1000 or 1001); any other
  close is recorded as a lost connection.

## LiveKit

Callback joins a LiveKit room as a participant, the way a caller from a web or phone
client would. It works with a self-hosted open-source LiveKit server.

```bash
pip install "callback-voice[livekit]"
```

```yaml
targets:
  my-agent:
    transport: livekit
    url: ws://127.0.0.1:7880        # the LiveKit server
    room_prefix: callback           # rooms are named <room_prefix>-<call id>
    # agent_identity: my-agent      # listen only to this participant (default: the first with audio)
    # agent_name: my-agent          # dispatch this agent into each room (for workers with explicit dispatch)
    # api_key_env: LIVEKIT_API_KEY  # env vars holding the server's API key and secret
    # api_secret_env: LIVEKIT_API_SECRET
```

For each call Callback creates the room `<room_prefix>-<call id>` (the call id is also
in the room metadata as `{"callback_call_id": "..."}`), joins as `callback-caller`,
publishes its voice as a microphone track, and waits up to 20 s for an agent to join
and publish audio. If none does, the run stops with exit code 2. Hanging up deletes
the room, which disconnects the agent; the agent hangs up by leaving the room.

Your agent has to be sent into these rooms. LiveKit Agents' automatic dispatch (its
default) sends an agent into every new room. A worker registered with an `agent_name`
uses explicit dispatch instead and ignores new rooms: set `agent_name` on the target
and Callback requests that agent in every room it creates. Otherwise have your agent
join rooms with your prefix. The transport has been tested with the bundled reference
agent and with LiveKit's own agent starter, running on a laptop and deployed to LiveKit
Cloud ([RESULTS.md](../RESULTS.md)).

Callback waits 20 s for an agent to join with audio, and that wait is fixed. LiveKit
Cloud's free plan scales an agent to zero between sessions and adds a 10–20 s cold start,
so the first call after an idle spell could time out (exit 2, never a pass). I made a
short warm-up call before each scenario and none of the counted calls timed out.

`expect.state` with a path (`webhook: /verify`) resolves against a WebSocket agent's
URL only. A LiveKit URL belongs to the media server, so give the full URL of your
agent's endpoint instead.

`callback doctor` checks that the server accepts connections and that the key and
secret are set.

### Try it locally with the bundled agent

```bash
brew install livekit                       # or see docs.livekit.io for other systems
livekit-server --dev                       # key devkey, secret secret; port 7880
```

In a second terminal:

```bash
export LIVEKIT_API_KEY=devkey LIVEKIT_API_SECRET=secret
callback agent serve --livekit-url ws://127.0.0.1:7880
```

The reference agent keeps serving WebSocket calls and also answers every new room
named `callback-…` on that server. Then, in your project, point the target at
`ws://127.0.0.1:7880` with `transport: livekit` and run `callback run scenarios` with
the same two variables exported. The development secret is short, so the JWT library
prints an `InsecureKeyLengthWarning`; a production key does not.

### What WebRTC adds

Audio through LiveKit is encoded (Opus) and passes a jitter buffer in each direction,
and Callback measures from its own side of the line, so those delays count. On one
laptop (Apple Silicon, server and agent on the same machine), the same reference agent
process ran the same scripted call three times over each transport:

| | WebSocket | LiveKit |
|---|---|---|
| Reply delay p95, per call | 0.64–0.67 s | 0.79–0.83 s |
| Time to stop when interrupted, per call | 0.49 s (all three) | 0.59–0.65 s |

A tone sent between two participants on that server arrived 55–61 ms later. A reply
delay takes a round trip (the caller's last words in, the agent's first words out), and
so does stopping when interrupted, so expect roughly 0.1–0.2 s more than over a raw
WebSocket, before any network distance. The `callback init` example expects a stop
within 0.6 s; over LiveKit the reference agent sits right at that line. Set limits for
what your callers would experience through your real transport, not the raw socket.

## Phone (Twilio)

**Status: tested only against a simulated Twilio (the REST API and the media stream),
not yet on a real call.** Opt-in, and it costs money: Twilio bills your account per
started minute.

**Only call numbers you own or have permission to call.** Callback records both sides
of every call. Whether you may record a call, and whether the other side must be told,
depends on where you and the person called are; check the rules that apply to you
(this is not legal advice). Callback prints this warning before any phone call.

```yaml
targets:
  my-phone-agent:
    transport: twilio
    to_number: "+15551234567"       # the agent's number (E.164)
    from_number: "+15557654321"     # a number on your Twilio account
    public_url: https://abc.example.com   # a tunnel to listen_port on this machine
    # listen_port: 8766
    # usd_per_minute: 0.014         # for the estimate only; check your Twilio rates
    # account_sid_env: TWILIO_ACCOUNT_SID
    # api_key_env: TWILIO_API_KEY
    # api_secret_env: TWILIO_API_SECRET
    # auth_token_env: TWILIO_AUTH_TOKEN
```

```bash
# Recommended: an API key (Twilio console, Account → API keys & tokens). It can be
# revoked on its own without changing the account's auth token.
export TWILIO_ACCOUNT_SID=AC... TWILIO_API_KEY=SK... TWILIO_API_SECRET=...
# Or the account's auth token:
export TWILIO_ACCOUNT_SID=AC... TWILIO_AUTH_TOKEN=...
```

When `TWILIO_API_KEY` is set, Callback signs in with the key and its secret and does not
use the auth token. The account SID is needed either way: it is part of every request.

For each call Callback serves a WebSocket on `127.0.0.1:<listen_port>`, then asks
Twilio's REST API to call `to_number` with a `<Connect><Stream>` instruction pointing
at `public_url`. Twilio needs to reach that port, so run a tunnel (for example ngrok or
cloudflared) from `public_url` to it. When the call is answered, Twilio streams the
agent's audio as 8 kHz mu-law and plays back what Callback sends. The stream address
contains a random token, so nothing else that finds the tunnel can join the call. The
call id is passed as the stream parameter `callback_call_id`.

- **Cost:** `callback run` adds the phone minutes to its estimate: each call counts its
  `max_duration_s` rounded up to whole minutes at `usd_per_minute`. A run over
  `cost_cap_usd` asks first (and refuses without a terminal unless you pass `--yes`).
- **One call at a time.** A run with a phone target refuses `concurrency` above 1.
- **No answer within 60 s** hangs up and stops the run with exit code 2.
- **Keypad input** is played as tones in the audio; Media Streams cannot send digits.
- **Narrowband audio.** Phone audio is 8 kHz, so speech recognition on both sides works
  with less detail than over a WebSocket at 16 kHz, and the phone network adds its own
  delay to every reply and every stop. Set limits for what your callers hear.
- **Trial accounts** can only call numbers verified in the Twilio console. Twilio's newer
  trials ("free units") do not include a phone number of your own ("Upgrade to unlock"),
  and the number on the console's "Try out Voice" page is a shared demo number that
  cannot be pointed at an agent, so a phone target needs an upgraded account.
- **End-state checks (`expect.state`).** The phone network does not carry Callback's
  call id to the number called, so the agent's system cannot look the call up by
  `call_id`. For a phone target Callback adds what that system can see to the webhook
  query: `provider`, `from_number`, `to_number`, `provider_call_ref` (the CallSid of
  Callback's side of the call) and `call_placed_at` / `call_ended_at` (Unix seconds,
  this machine's clock). Use them to find the call, for example by the caller's number
  and the time. Give the webhook as a full URL: a phone target has no agent URL for a
  path to resolve against. The bundled reference agent finds the one call that began
  in that time and refuses (409) if there are several.

`callback doctor` checks that the credentials are set. It never dials.

Phone calls need no extra: Callback talks to Twilio's REST API and media stream itself.

### Putting a WebSocket agent behind a number

To test a phone path with an agent that speaks the WebSocket protocol above (the
reference agents, for example), put it behind a Twilio number with the phone bridge:

```bash
callback agent serve --port 8765                 # or your own WebSocket agent
callback agent phone-bridge --agent-url ws://127.0.0.1:8765 \
    --port 8767 --public-url https://def.example.com   # a tunnel to port 8767
```

It prints the TwiML to set on the number (A call comes in → TwiML Bin). Each call to
the number is then relayed to the agent, converted between 8 kHz mu-law and 16 kHz
PCM16. `X-Callback-Call-Id` carries the provider's reference for that call (a Twilio
CallSid), not Callback's call id: the phone network does not pass it from the caller's
side to the number. Keypad presses arrive as `dtmf`
messages and the caller hanging up as `hangup`. The agent closing its WebSocket ends
the call. The bridge passes the agent's audio on as it arrives, so an agent must send
it at the pace it should be heard, as over a plain WebSocket. The stream address holds
a random token; set `CALLBACK_PHONE_BRIDGE_TOKEN` to keep it across restarts.
`--press-key-after 8` waits that long, presses 1 and only then connects the agent, for
a trial account's message at the start of each call.
