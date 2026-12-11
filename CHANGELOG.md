# Changelog

## 0.2.0 (2026-12-11)

Phone calls, a check that the agent said what it saved, and replay that says where a
call changed. Phone calls are tested against a simulated Twilio on one machine
(`scripts/simulated_twilio.py`); no call has gone through real Twilio yet.

### Added

- **Call agents over a real phone number** (`transport: twilio`). Callback asks
  Twilio's REST API to call the agent's number and exchanges the call's audio over a
  media stream through a tunnel you run. Before any phone call, `callback run` and
  `callback replay` print a warning to call only numbers you own or may call, with a
  note on recording and consent rules. Phone minutes count toward the cost estimate and
  `cost_cap_usd`; phone runs refuse `concurrency` above 1; missing credentials stop the
  run before it starts. `callback doctor` checks the credentials and never dials. No
  extra is needed. See [docs/transports.md](docs/transports.md).
- **`callback agent phone-bridge`** puts a WebSocket agent, such as the bundled
  reference agents, behind a phone number. It prints the TwiML for the number and
  relays each call to the agent with keypad presses and hangup. `--press-key-after`
  gets past a trial account's message.
- **End-state checks over the phone.** The phone network does not carry Callback's
  call id, so for phone targets the state webhook query also carries `provider`,
  `from_number`, `to_number`, `provider_call_ref`, `call_placed_at` and
  `call_ended_at`. The reference agent uses the times to find the call and answers 409
  if several calls match. Other transports send the same query as before.
- **Other phone providers** can be added with two small pieces: the media-stream format
  and the call control. The warning, cost cap, one-call limit, stream token, resampling
  and hangup are shared. See [docs/bridges.md](docs/bridges.md).
- `scripts/simulated_twilio.py` stands in for Twilio on one machine, with an optional
  network delay and a trial-account key gate, for testing the whole chain at no cost.
- **Said vs saved.** `expect.state.said_as_saved` checks that the agent told the caller
  what it actually saved: a time, a count, a code or a word, with the expected value
  taken from the state the webhook returned. For a time or a count only the agent's
  last mention counts. This catches an agent that confirms 7:30 PM and saves 8:30 PM
  even when an AI caller picks the time and the state check must accept a range. It is
  checked on the agent's audio like `entities_spoken`, so a doubtful transcription goes
  to review instead of failing the agent. The AI-caller booking scenario uses it.
- **Replay says where a call changed.** When a replayed call does not reproduce,
  `callback replay` prints the first caller line that differs and the first agent reply
  that differs (compared word by word), and says when the agent answered differently
  first. Replay makes the caller exact, not the agent: an agent that mishears a line it
  heard right before shows up here instead of as an unexplained difference.
- **The cost line shows a typical figure.** Before a run, Callback prints what calls
  like the measured ones cost next to the upper bound (for example "≈ $0.02 (at most
  $0.12)"). The cost cap still checks the upper bound.
- **A passing LiveKit run no longer exits -6.** On macOS 27 the LiveKit SDK's native
  side aborted while Python shut down, after the run had finished and written its
  results, so the process exited with SIGABRT instead of the run's code. Callback now
  leaves without that teardown when the SDK was loaded.
- **Twilio API keys.** Set `TWILIO_API_KEY` and `TWILIO_API_SECRET` (with
  `TWILIO_ACCOUNT_SID`) to sign in with an API key, as Twilio recommends, instead of the
  account's auth token.

## 0.1.2 (2026-10-03)

### Added

- **`agent_name` on LiveKit targets.** A LiveKit Agents worker registered with an
  `agent_name` only joins rooms it is explicitly sent to, so Callback waited 20 s for an
  agent that never came. Set `agent_name` and Callback asks for that agent in every room
  it creates. See [docs/transports.md](docs/transports.md).
- **Folded interruptions.** When a caller cuts in and the agent does not answer on its
  own but works the point into its next full reply, the turn no longer counts in
  `unanswered_turns`. It is reported in a new `folded_turns` metric and as a warning on
  the timeline. The match is a word-overlap check on the recognised speech: a content
  word the interruption introduced must appear in the agent's next reply. A late,
  cut-off acknowledgement over the caller's next line is not that reply.

### Changed

- **A redesigned report.** The report now leads with what ran and what was measured ("24
  calls ran. 5 of 6 checks went above target at least once"), not a verdict on the agent.
  *Check by check* shows, for each limit, how many calls stayed within it and what was
  measured, so what held sits beside what did not. *What stood out* lists the behaviours
  that went above target, each with its number and limit, a small picture of the moment it
  happened and a **Hear it** button. *Every call* shows all calls as aligned tapes,
  grouped by scenario and numbered, so a pattern shows at a glance, with what went above
  target written under each row. Each problem row names every call it happened in, the worst
  case, and a typical moment whose picture matches its number; a call picker sits above the
  player. The summary and titles use
  observational wording ("Replies slower than the limit"). The call player and the numbers
  (now a dot, a 95% range and a limit on one line) keep everything they had: timeline,
  zoom, shortcuts, audio, baseline comparison. It opens on the call with the worst
  problem, and is still one file that opens offline (it embeds a 22 KB subset of the
  Bricolage Grotesque typeface, SIL OFL).
- **One clause per kind of problem.** When many scenarios had the same problem with
  different numbers, the summary sentence repeated it once per scenario ("replies too
  slowly (3.69 s…), replies too slowly (3.62 s…)"). It now says it once, with the worst
  case, and the report lists every kind of problem instead of the first three.

### Fixed

- **The report's speech view no longer shows the caller's words as the agent's.** For a
  call with a transcript, each agent stretch carried the text of every overlapping turn,
  the caller's included, and repeated a whole turn on each piece. Each stretch now carries
  only the agent's own words inside it. No metric changes.

## 0.1.1 (2026-09-30)

Fixes for problems found by a 100-call run against the bundled reference agents
([results](results/README.md)).

### Fixed

- **Plain-English `must_not` rules without a judge are reported as not checked.**
  They need the LLM judge; without one they were dropped and the call's policy
  check read as a pass. Now each call records `rules_not_checked`, `callback run`
  warns before the first call, and the report says so at the top.
- **Replayed AI callers keep their live timing.** Recordings kept only the caller's
  words, so on replay the caller answered instantly, cut into the agent's pauses
  and could change the call. Recordings now keep each line's timing (format
  version 2) and replay waits the same. Recordings made with 0.1.0 still replay,
  with a note in the call's event log; re-record them with `--record`.
- **Leak rules in the bundled scenarios match the sentence, not guest names.**
  Speech recognition spelled the guest name differently, so rules listing names
  missed every leak. The AI-caller scenario also gets a leak rule. See "Writing
  `must_not` rules" in [docs/testing.md](docs/testing.md).
- **Actual LLM use is recorded.** `results.json` records the caller's and judge's
  requests, tokens and cost per call and in total, and `callback run` prints them;
  before, only the estimate before the run existed.
- The buggy reference agent no longer logs one stop decision many times.

### Known limitations (planned for 0.2)

- **"Says one thing, saves another" is not caught with AI callers.** When the caller
  improvises, the scenario cannot know in advance which time it will pick, so the
  end-state check accepts a range; an agent that confirms 7:30 PM on the call and
  saves 8:30 PM passes it. A check comparing what the agent confirmed on the call
  with what it saved is planned. (Fixed in 0.2.0: `said_as_saved`.)

## 0.1.0 (2026-09-29)

First release: `callback run`, `demo`, `init`, `doctor`, `replay` and `baseline`;
WebSocket and LiveKit transports; chaos scenarios; HTML, JSON and JUnit reports.
