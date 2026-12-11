---
name: callback
description: Test a voice agent with Callback (pip package callback-voice). Use when the user wants to test, regression-check or chaos-test a voice agent (WebSocket, LiveKit or a phone number), write a Callback scenario, run Callback in CI, read a Callback report or results.json, or find out why a voice-agent call failed (slow replies, talking over interruptions, stopping for "mm-hmm", wrong facts read back, wrong end state).
---

# Testing a voice agent with Callback

Callback calls a voice agent with a simulated caller, disturbs the call on purpose
(interruptions, "mm-hmm", silence, noise, a bad line), records both sides on one clock
and scores the call from the recording. Exit code 0 pass, 1 fail or regression, 2
could not run (config or runtime error; never a pass). Everything runs locally; scripted
callers need no API key.

Docs: https://github.com/imshivamb/callback (README, `docs/transports.md`,
`docs/testing.md`, `docs/ci-example.md`).

## 1. Set up

```bash
brew install espeak-ng                 # Debian/Ubuntu: sudo apt install espeak-ng
pip install "callback-voice[local]"    # Python 3.12+; local speech models, no keys
callback init                          # writes callback.yaml and scenarios/example.yaml
callback doctor                        # checks audio, models, keys and targets; never dials
```

`callback demo` calls a bundled agent with planted bugs and opens a report: use it to
see what output looks like before wiring a real agent. Add `.callback/` to `.gitignore`.

## 2. Point it at the agent

Edit `targets` in `callback.yaml`. Secrets never go in the file: only names of env vars
(a `.env` next to it is loaded).

- **WebSocket:** `transport: websocket`, `url: ws://...`. Binary messages are raw PCM16
  little-endian mono at `sample_rate` (default 16000), both ways, sent at real-time
  pace. Callback sends `{"type": "hangup"}` and `{"type": "dtmf", "digits": "1"}` as
  text. The call id arrives in the `X-Callback-Call-Id` header. The agent hangs up by
  closing with code 1000 or 1001.
- **LiveKit:** `transport: livekit` (needs the `livekit` extra); Callback creates a
  room and joins as the caller. Set `agent_name` if the worker registers one.
- **Phone:** `transport: twilio` with `to_number`, `from_number`, `public_url` (a tunnel
  to `listen_port`). Paid by the user; only numbers they own or may call. Phone runs
  are one call at a time and stop at `cost_cap_usd`.

Read `docs/transports.md` for the full options before changing a target. If the agent
has none of these, a small bridge is described in `docs/bridges.md`.

## 3. Write a scenario

One YAML file per scenario. Prefer a scripted caller (fixed lines: no LLM, no cost,
exactly repeatable). Check it with `callback validate scenarios/`.

```yaml
id: move-booking-interrupted
agent: my-agent                 # a key under targets in callback.yaml
trials: 3
max_duration_s: 120
caller:
  persona: "Arjun, calling on his lunch break"
  goal: "Move booking DX7Q2 to Saturday evening"
  voice: male_us_1
  script:
    - "Hi, I need to move my booking to Saturday."
    - "It's D X 7 Q 2."
    - "Seven thirty works."
    - "No, that's all. Thanks, bye."
chaos:
  noise: {bed: street, snr_db: 15}            # street, cafe, office, wind, hum or a file
  events:
    - barge_in: {on: agent_turn, turn: 2, after_s: 0.8, say: "Sorry, it's for Saturday evening."}
    - backchannel: {on: agent_turn, every: 1, after_s: 2.0, say: ["mm-hmm", "okay"]}
expect:
  thresholds: {response_latency_p95_s: 1.5, time_to_yield_p95_s: 0.6}
  state:                                      # asks the agent's system what really changed
    webhook: /verify
    match: {status: moved, day: saturday, hour: 19, minute: 30}
  entities_spoken:                            # facts the agent must say correctly
    - DX7Q2
    - {time: "7:30 PM", label: new time}
  must_not:
    - {says: "\\bthe \\w+ party (already )?(has|is booked)", why: "reveals another guest's booking"}
```

- Without `script`, an AI caller improvises from `persona` and `goal` (Gemini free tier
  with `GEMINI_API_KEY`, or `--local` with Ollama). Its lines are recorded and replayed
  on later runs, so reruns cost nothing. With an AI caller `match` must accept a range
  (`hour_between: [19, 21]`); add `said_as_saved: [{time: [hour, minute]}]` under
  `state` to check the agent told the caller what it actually saved.
- Other chaos events: `silence`, `packet_loss`, `jitter`, `change_mind`,
  `repeat_request`, `ask_for_human`, `dtmf`, `rate_change`. Options for each are in
  `src/callback_voice/chaos/params/` of the package.
- `must_not` patterns run on a transcript of the agent's audio: match the shape of a
  sentence, not exact names (speech recognition spells names freely). Plain-English
  rules need the optional LLM judge; without one they are reported as not checked, never
  as passed.
- Judge scores (`method: judge`) are advisory and never fail a run. Only deterministic
  metrics do.

## 4. Run and read the result

```bash
callback run scenarios                        # a file or a folder
callback run scenarios --agent other-target  # same suite, another target
callback replay <call_id>                     # re-run one call exactly (same seed, caller, chaos)
```

Each run writes `.callback/runs/<run_id>/`:

- `report.html`: one offline file. Open it for a person: what went above its limit, a
  picture of the moment and a button to hear it.
- `results.json`: for you. Top level `passed`, `exit_code`; per scenario
  `aggregates` and `failure_reasons`; per call (`scenarios[].trials[]`) `metrics`,
  `verifier_results`, `failure_reasons`, `review` (facts a person should listen to,
  not failures), `error`, and `call.transcript`.
- `junit.xml` for CI, and `calls/<call_id>/call.wav` (left caller, right agent) plus
  `events.jsonl` (every chaos action with intended and actual time).

When explaining a failure, quote the `failure_reasons` text and the numbers with their
limits, and say which call. Do not call a run passed if the exit code was 2.

## 5. Gate a CI job on it

```bash
callback run scenarios -n 5 --seed 0
callback baseline save main                    # once, from a run on the CI machine type
callback run scenarios -n 5 --baseline main    # exit 1 on a regression, even under the limits
```

Record the baseline on the same kind of machine CI uses. See `docs/ci-example.md` for a
GitHub Actions workflow.
