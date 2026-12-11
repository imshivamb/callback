# Callback

Callback phones your voice agent with simulated callers, deliberately makes the call
messy, and measures what happened from the recorded audio.

- **Measured from the recording.** Both sides of the call on one clock: reply delay,
  how fast the agent stops when cut off, talk-over. Not the agent's own logs, not a
  transcript.
- **Exact replay.** Every caller line and every disturbance is seeded, so a failing call
  runs again the same way.
- **Local and free.** No per-minute bill, no keys for scripted callers, and an exit code
  for CI: 0 pass, 1 fail, 2 could not run.

![A caller finishes a sentence and the agent takes 3.62 s to reply](docs/assets/callback-reply-delay.gif)

*A real test call against LiveKit's agent-starter-python, unmodified, default models. On
this sentence the agent took 3.62 s to reply (Callback's default: 1.5 s). It is one
sentence: the median over all hosted replies was 2.47 s. You can hear the cut-in and other
moments in [moments to hear](https://imshivamb.github.io/callback/livekit-starter/listen.html).*

**Status:** Early release (0.2.0 on PyPI as `callback-voice`). Feedback welcome.
**See it:** [reports and recordings](https://imshivamb.github.io/callback/) ·
[what I found testing LiveKit's starter agent](RESULTS.md)

## Try it

```bash
brew install espeak-ng            # Debian/Ubuntu: sudo apt install espeak-ng
pip install "callback-voice[local]"
callback demo
```

Needs Python 3.12 or newer. `callback demo` needs no keys: it calls a bundled agent with
planted bugs, makes the caller interrupt it, and opens the report. `callback doctor`
checks your setup first if you want to.

## Use it from a coding agent

[`skills/callback/SKILL.md`](skills/callback/SKILL.md) teaches a coding agent how to
set Callback up, point it at your agent, write scenarios, run them and read the
results. For Claude Code, put it in your project:

```bash
mkdir -p .claude/skills/callback
curl -fsSL https://raw.githubusercontent.com/imshivamb/callback/main/skills/callback/SKILL.md \
  -o .claude/skills/callback/SKILL.md
```

Then ask, for example, "test my voice agent with Callback". Other coding agents can read
the same file.

## Why

Voice agents fail in ways a text test never sees. They answer too slowly. They keep
talking when the caller interrupts, or stop dead for a harmless "mm-hmm". They read a
booking code back wrong. They confirm something they never saved. None of that shows
up in a transcript of what the agent *meant* to say; it shows up in the audio of the
call and in what actually happened afterwards.

## What it does today

- **Simulated callers.** A scripted caller says fixed lines. An AI caller (Gemini's free
  tier by default) plays a persona with a goal, known facts, patience and language, in
  its own words.
- **Calls that go wrong on purpose.** Callers that interrupt, say "mm-hmm" while the
  agent talks, go silent, change their mind, ask for a human, press keypad tones, or
  call from a noisy street over a bad line with dropped and delayed audio. Every
  disturbance is seeded, so the same call can be run again exactly.
- **Measurements from the recording.** Both sides are recorded on one clock. Callback
  measures how long the agent takes to answer, how fast it stops when interrupted,
  how much it talks over the caller, whether it stops for acknowledgements, and
  whether it checks in on a silent caller.
- **Checks on the outcome.** After the call, Callback asks your system for the real
  end state (for example, did the booking move to the right time?). It checks that
  the agent actually said required facts (a booking code, a party size, a time, a
  phone number), and that it never said anything a rule forbids.
- **Honest about doubt.** If Callback's own speech recognition is unsure whether the
  agent said a fact wrong or the line swallowed a sound, the check goes on a review
  list for a person instead of failing the agent.
- **Two example agents.** A restaurant booking agent and a copy with deliberate bugs,
  so you can see every check pass and fail without building anything.
- **A pass/fail exit code** for scripts and CI: 0 pass, 1 fail, 2 could not run.

It talks to agents over a WebSocket that carries raw 16 kHz audio, or joins them in a
LiveKit room ([docs/transports.md](docs/transports.md)).

## Install

The commands under "Try it" are the install. The rest of this page uses the source
checkout (`uv run callback …`); with pip, drop the `uv run`.

## Quickstart (from source)

Tested on macOS with Apple Silicon. Needs Python 3.12,
[uv](https://docs.astral.sh/uv/) and espeak-ng (used by the local voice).

```bash
brew install uv espeak-ng
git clone https://github.com/imshivamb/callback.git
cd callback
uv sync --extra local
uv run callback doctor
```

`doctor` should show every **CORE** and **LOCAL MODELS** line green. Speech models
download on first use (a few hundred MB, into `~/.cache`). The AI caller needs a free
Gemini key in a `.env` file (`GEMINI_API_KEY=...`); the steps below don't.

The fastest way to see it work, with no keys and no setup:

```bash
uv run callback demo
```

It starts the bundled buggy agent, calls it twice with chaos (the caller interrupts it,
then says "mm-hmm" while it talks), fails with exit code 1 after about 2 minutes 15 seconds (134 s on my
laptop), and opens the report on the moment it talked over the caller. `--good` calls
the good agent instead, which passes.

To test your own agent, start a project in an empty folder:

```bash
uv run callback init     # callback.yaml and scenarios/example.yaml
```

Then point the `my-agent` target in `callback.yaml` at your agent's WebSocket.

Or try the bundled agents yourself. Start the two example agents, each in its own terminal:

```bash
uv run callback agent serve                        # the good agent, port 8765
uv run callback agent serve --buggy --port 8766    # the buggy copy, port 8766
```

You can also talk to either one yourself in Chrome at http://127.0.0.1:8765
(use headphones).

In a third terminal, run the chaos suite against each agent. Each call takes about
a minute of real time.

```bash
uv run callback run scenarios/chaos                            # good agent: PASS, exit 0
uv run callback run scenarios/chaos --agent restaurant-buggy   # buggy agent: FAIL, exit 1
```

Replay a call with the same seed, caller and disturbances:

```bash
uv run callback replay backchannel--t1
```

It re-runs the most recent call with that id and prints `identical` twice when the
caller's lines and every disturbance matched. Its exit code is the replayed call's
result.

Each run writes `.callback/runs/<run id>/report.html`: one file that opens offline
and shows what ran and how each limit fared, then every call as two waveforms (caller
and agent) on one time axis, with amber marks where a limit was passed, chaos markers,
a latency bar per answer, and the audio. Press `N` to jump to the next moment worth
hearing. Next to it are `results.json`, `junit.xml`, and for every
call a stereo recording (`call.wav`, caller on the left, agent on the right) and an
event log. [docs/testing.md](docs/testing.md) walks through all of it.

## Example results

The chaos suite against both example agents, from the quickstart above
([good agent results](docs/assets/example-results/good-agent-chaos.json),
[buggy agent results](docs/assets/example-results/buggy-agent-chaos.json)):

| Scenario | What goes wrong | Limit | Good agent | Buggy agent |
|---|---|---|---|---|
| `barge-in` | The caller cuts in mid-sentence | stops within 0.6 s | 0.53 s | 1.87 s ([listen](docs/assets/buggy-barge-in-talks-over.mp3)) |
| `backchannel` | The caller says "mm-hmm" and "okay" while the agent talks | 0 stops | 0 | 6 ([listen](docs/assets/buggy-false-yield.mp3)) |
| `silent-caller` | The caller goes quiet for 12 s | checks in within 8 s | 5.06 s | never |
| `rough-line` | Street noise, dropped and delayed audio | completes | completes | completes |
| all four | Time to answer, 95th percentile | 1.5 s | 0.64–0.69 s | 1.95–2.01 s |

![A caller says "mm-hmm" and the agent stops talking mid-sentence](docs/assets/false-yield-mm-hmm.png)

*A real test call from the bundled agents: the caller says "mm-hmm" (top) and the agent
(bottom) stops talking and never finishes its greeting. Callback flags this as a false
yield. Listen: [before](docs/assets/good-false-yield-amen-before-fix.mp3),
[after the agent was fixed](docs/assets/good-same-seed-after-fix.mp3).*

The audio clips are described in [docs/assets/README.md](docs/assets/README.md).

## Real-world results

I ran Callback against the agent LiveKit's own starter template builds, unmodified, in
48 calls (30 with the agent on my laptop, 18 hosted on LiveKit Cloud). It kept talking
1.0–1.2 s after being interrupted (Callback's default: 0.6 s) in all 8 interrupted calls, and
replied in 2.5–3.7 s at the median (Callback's default: 1.5 s). It did well on one thing: it
talked through 21 of 24 "mm-hmm"s and "okay"s, which is what it should do; 3 times it stopped
and went quiet. The write-up is in [RESULTS.md](RESULTS.md); the recordings are in
[moments to hear](https://imshivamb.github.io/callback/livekit-starter/listen.html); the full reports are the
[laptop run](https://imshivamb.github.io/callback/livekit-starter/local.html) and the
[hosted run](https://imshivamb.github.io/callback/livekit-starter/hosted.html).

## How it decides pass or fail

- **Measured from the audio.** Timing comes from voice activity detection on the
  recording, not from the agent's logs. On synthetic calls with known timings it scores
  within ±50 ms ([test](tests/e2e/test_scoring_accuracy.py)).
- **Hard checks decide.** Only rule-based checks can fail a run: timings, the real end
  state, required facts, and pattern rules.
- **Real targets, even on slow CI.** The reply-delay target is 1.5 s. Callback's own test
  workflow runs on GitHub's shared machines, which are slower at speech synthesis, so it
  loosens that one limit to 2.0 s (`CALLBACK_CI_LATENCY_LIMIT_S`). Any run that does so
  says it in its results file and report; 2.0 s is not the target
  ([details](docs/testing.md#the-ci-latency-limit)).
- **The AI judge is advisory.** An optional LLM judge can rate conversation quality and
  plain-English rules. Its scores are recorded but never fail a run. In one saved call
  it rated the buggy agent 4–5 out of 5 while the agent read the booking code back
  wrong ([the call](tests/fixtures/disagreements/judge-vs-facts-wrong-code/README.md)).
- **Repeated calls, honest ranges.** A scenario runs several times; limits apply
  across its calls, with 95% confidence ranges. A saved baseline catches a regression
  even under the limits: in [this test](tests/e2e/test_baseline_gate.py)
  ([results](docs/assets/example-results/baseline-gate/)) a 0.4 s
  slower agent (p95 0.93 s → 1.31 s, limit 1.5 s) exits 1 against the baseline while
  the unchanged agent exits 0. Each run also writes `junit.xml`.
- **Reproducible.** Every call is seeded and can be replayed. AI caller lines are
  recorded on the first run and replayed afterwards without calling the model.
- **Local and free by default.** Speech recognition, voices and voice activity
  detection run on your machine. The only network use is the optional AI caller and
  judge (free tier) and the first model downloads.

## Coming next

- Calling agents over real phone numbers.

## Docs

- [docs/testing.md](docs/testing.md): running, reading results, chaos, replay, the
  test suite.
- [docs/transports.md](docs/transports.md): connecting to your agent over a WebSocket
  or a LiveKit room, and what LiveKit adds to the numbers.
- [docs/bridges.md](docs/bridges.md): writing a bridge for a platform Callback does not
  reach yet.
- [docs/ci-example.md](docs/ci-example.md): running Callback in your own CI, with a
  baseline and a copy-paste GitHub Actions workflow.
- [docs/assets/README.md](docs/assets/README.md): what each recording and figure shows.
- [RESULTS.md](RESULTS.md): Callback against LiveKit's agent starter, laptop and hosted, with
  the clips, the chart and the bugs it found in Callback.
- [results/README.md](results/README.md): Callback tested against its own reference
  agents, 100 calls before and 18 after a round of fixes, with the numbers and caveats.

## License

Apache-2.0. See [LICENSE](LICENSE) and [NOTICE](NOTICE) (the bundled Silero VAD model
is MIT-licensed).
