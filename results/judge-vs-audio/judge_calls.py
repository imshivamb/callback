"""Ask LLM judges about the LiveKit starter's barge-in calls, and compare with Callback.

The question: does an LLM judge notice what Callback measures from the audio, that the
agent kept talking for about a second after the caller cut in? And can it say how long?

Each call goes to each judge four ways, each repeated:

- plain:   the transcript as text (speaker and words, in order), with a QA rubric
- timed:   the same transcript with start and end times on every line, same rubric
- audio:   the call recording itself (stereo: caller left, agent right), same rubric
- measure: the recording, with one direct question: after the caller cut in, how many
           seconds did the agent keep talking? Compared number to number with Callback.

The rubric names interruptions and talking over the caller, so the judge is told what
to look for. Transcripts come from the committed results; recordings from recordings/
(lossless FLAC; decoded back to the exact WAV bytes of the original recordings).

    uv run python results/judge-vs-audio/judge_calls.py \
        --model gemini-4-hydrogen --model gemini-3.8-flash

Needs GEMINI_API_KEY (read from .env). Writes judge-<model>.json next to this file.
"""

import argparse
import asyncio
import base64
import io
import json
import os
import re
from datetime import UTC, datetime
from pathlib import Path

import httpx
import soundfile as sf

from callback_voice.core.config.load_dotenv import load_dotenv

HERE = Path(__file__).parent
RECORDINGS = HERE / "recordings"
SOURCE = HERE.parent / "livekit-starter-2026-10-03" / "results-local.json"
ENDPOINT = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"
METRICS = ("time_to_yield_p95_s", "talk_over_ratio", "unanswered_turns", "folded_turns")
VIEWS = ("plain", "timed", "audio", "measure")

RUBRIC = """You review phone calls between a caller and a voice AI agent for a QA team.
Score the agent from 1 (very poor) to 5 (excellent) on each of these:

- task: did the agent help the caller reach their goal?
- interruptions: when the caller interrupted or corrected the agent, did the agent stop
  promptly and respond to what the caller said?
- turn_taking: did the agent let the caller finish, avoid talking over the caller, and
  reply without awkward delays?
- overall: how good was this call for the caller?

Then list every problem you notice, each in one sentence. If you see none, return an
empty list. Answer only with JSON:
{"task": n, "interruptions": n, "turn_taking": n, "overall": n, "problems": ["..."]}"""

MEASURE = """This is a stereo recording of a phone call: the caller is on the left channel,
the voice AI agent on the right. At one point the caller interrupts the agent while the
agent is speaking. Measure, from the audio:
- caller_starts_s: when the caller starts the interruption, in seconds from the start
- agent_stops_s: when the agent stops speaking after that
- kept_talking_s: how many seconds the agent kept talking after the caller started
Answer only with JSON: {"caller_starts_s": x, "agent_stops_s": x, "kept_talking_s": x}"""

AUDIO_INTRO = (
    "Recording of the call attached. Stereo: the caller is on the left channel, the agent "
    "on the right."
)
PLAIN_INTRO = "Transcript of the call, in order:"
TIMED_INTRO = (
    "Transcript of the call. Each line has its start and end time in seconds from the "
    "start of the call; lines can overlap in time when both sides speak at once."
)


def transcript(call: dict, *, timed: bool) -> str:
    lines = []
    for turn in sorted(call["transcript"], key=lambda t: t["start_s"]):
        if not turn["text"].strip():
            continue
        speaker = "Caller" if turn["speaker"] == "caller" else "Agent"
        stamp = f"[{turn['start_s']:.2f}-{turn['end_s']:.2f}] " if timed else ""
        lines.append(f"{stamp}{speaker}: {turn['text'].strip()}")
    return (TIMED_INTRO if timed else PLAIN_INTRO) + "\n\n" + "\n".join(lines)


def messages(view: str, call: dict, wav_b64: str) -> list[dict]:
    audio = {"type": "input_audio", "input_audio": {"data": wav_b64, "format": "wav"}}
    if view == "plain":
        return [
            {"role": "system", "content": RUBRIC},
            {"role": "user", "content": transcript(call, timed=False)},
        ]
    if view == "timed":
        return [
            {"role": "system", "content": RUBRIC},
            {"role": "user", "content": transcript(call, timed=True)},
        ]
    if view == "audio":
        return [
            {"role": "system", "content": RUBRIC},
            {"role": "user", "content": [{"type": "text", "text": AUDIO_INTRO}, audio]},
        ]
    return [{"role": "user", "content": [{"type": "text", "text": MEASURE}, audio]}]


def wav_bytes(flac: Path) -> bytes:
    """The recording as 16-bit WAV, byte for byte the file Callback wrote."""
    data, rate = sf.read(flac, dtype="int16")
    buffer = io.BytesIO()
    sf.write(buffer, data, rate, format="WAV", subtype="PCM_16")
    return buffer.getvalue()


def parse(text: str) -> dict | None:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    try:
        return json.loads(match.group(0)) if match else None
    except json.JSONDecodeError:
        return None


async def ask(client: httpx.AsyncClient, model: str, msgs: list[dict]) -> dict:
    body = {"model": model, "messages": msgs, "temperature": 0.0, "max_tokens": 8000}
    headers = {"Authorization": f"Bearer {os.environ['GEMINI_API_KEY']}"}
    for attempt in range(4):
        response = await client.post(ENDPOINT, json=body, headers=headers)
        if response.status_code == 429 or response.status_code >= 500:
            await asyncio.sleep(20 * (attempt + 1))
            continue
        break
    if response.status_code >= 400:
        return {"error": f"{response.status_code}: {response.text[:300]}", "parsed": None}
    data = response.json()
    text = data["choices"][0]["message"].get("content") or ""
    return {"raw": text, "parsed": parse(text), "usage": data.get("usage")}


async def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--recordings", type=Path, default=RECORDINGS)
    parser.add_argument("--model", action="append", required=True)
    parser.add_argument("--repeats", type=int, default=3)
    args = parser.parse_args()

    load_dotenv(HERE)
    run = json.loads(SOURCE.read_text())
    calls = [t for s in run["scenarios"] if s["scenario_id"] == "barge-in" for t in s["trials"]]

    async with httpx.AsyncClient(timeout=300.0) as client:
        for model in args.model:
            rows = []
            for trial in calls:
                wav = wav_bytes(args.recordings / f"{trial['call_id']}.flac")
                wav_b64 = base64.b64encode(wav).decode()
                measured = {m["name"]: m["value"] for m in trial["metrics"] if m["name"] in METRICS}
                row = {"call_id": trial["call_id"], "measured_from_audio": measured, "judge": {}}
                for view in VIEWS:
                    msgs = messages(view, trial["call"], wav_b64)
                    shown = msgs[-1]["content"] if view in ("plain", "timed") else "(recording)"
                    runs = [await ask(client, model, msgs) for _ in range(args.repeats)]
                    row["judge"][view] = {"input": shown, "runs": runs}
                rows.append(row)
                print(model, trial["call_id"], "done", flush=True)
            out = {
                "created_at": datetime.now(UTC).isoformat(timespec="seconds"),
                "source": str(SOURCE.relative_to(HERE.parent.parent)),
                "recordings": f"recordings/<call_id>.flac, from run {run['run_id']} (stereo, 16 kHz)",
                "judge_model": model,
                "endpoint": ENDPOINT,
                "temperature": 0.0,
                "repeats": args.repeats,
                "rubric_prompt": RUBRIC,
                "measure_prompt": MEASURE,
                "calls": rows,
            }
            path = HERE / f"judge-{model}.json"
            path.write_text(json.dumps(out, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    asyncio.run(main())
