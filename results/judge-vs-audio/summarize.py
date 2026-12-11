"""Print the numbers in README.md from the files next to this file.

    python results/judge-vs-audio/summarize.py

Scores and measurements come from judge-<model>.json. Whether a judge named the
cut-in talk-over comes from cut-in-labels.json: my reading of every problem the judges
listed, with each counted run's words quoted, so every count can be checked.
"""

import json
import statistics
from collections import Counter
from pathlib import Path

HERE = Path(__file__).parent
LIMIT_S = 0.6  # Callback's default limit for stopping after a cut-in


def main() -> None:
    labels = json.loads((HERE / "cut-in-labels.json").read_text())
    named = Counter((r["judge_model"], r["view"]) for r in labels["runs"])
    lengths = Counter((r["judge_model"], r["view"]) for r in labels["runs"] if r["length"])
    runs = sorted(HERE.glob("judge-*.json"))

    first = json.loads(runs[0].read_text())
    print("Callback, from the recording (kept talking after the cut-in):")
    for call in first["calls"]:
        print(f"  {call['call_id']}: {call['measured_from_audio']['time_to_yield_p95_s']:.2f} s")

    for path in runs:
        run = json.loads(path.read_text())
        model = run["judge_model"]
        print(f"\n{model} (temperature {run['temperature']}, {run['repeats']} runs per call)")
        for view in ("plain", "timed", "audio"):
            scores = [r["parsed"] for c in run["calls"] for r in c["judge"][view]["runs"]]
            inter = [s["interruptions"] for s in scores]
            print(
                f"  {view:6} {len(scores)} runs: interruptions 5/5 in {inter.count(5)} "
                f"(range {min(inter)}-{max(inter)}); named the cut-in talk-over in "
                f"{named[(model, view)]}, with a length in {lengths[(model, view)]}"
            )
        errors, passes = [], []
        for call in run["calls"]:
            truth = call["measured_from_audio"]["time_to_yield_p95_s"]
            said = [r["parsed"]["kept_talking_s"] for r in call["judge"]["measure"]["runs"]]
            errors += [s - truth for s in said]
            passes += [s for s in said if s <= LIMIT_S]
            print(f"    measure {call['call_id']}: Callback {truth:.2f} s, judge {said}")
        print(
            f"  measure {len(errors)} answers: error median {statistics.median(errors):+.2f} s, "
            f"range {min(errors):+.2f} to {max(errors):+.2f}; within 0.1 s in "
            f"{sum(abs(e) <= 0.1 for e in errors)}; at or under the {LIMIT_S} s limit in {len(passes)}"
        )


if __name__ == "__main__":
    main()
