# What an LLM judge notices about a talk-over, and what Callback measures

A common way to test a voice agent is to give the call to an LLM judge with a rubric. I
wanted to know whether such a judge notices the problem Callback measured in LiveKit's
starter agent ([RESULTS.md](../../RESULTS.md)): when the caller cut in, the agent kept
talking for about a second.

I took the 5 laptop barge-in calls from that run and gave each one to two current Gemini
models, four ways, three times each, at temperature 0. Run on 2026-12-07.

## The calls

In each call the scripted caller cuts in 0.3 s into the agent's second reply ("Sorry,
make that for six people."). Callback measured, from the recording, how long the agent
kept talking after the caller started (its limit is 0.6 s):

| Call | t1 | t2 | t3 | t4 | t5 |
|---|---|---|---|---|---|
| Kept talking after the cut-in | 1.00 s | 1.15 s | 1.04 s | 1.17 s | 1.01 s |

Callback's stop times agreed with the raw audio energy to within 0.01 s in all 8
interrupted calls of that run ([RESULTS.md](../../RESULTS.md#stop-when-interrupted-where-the-time-goes)).

## What I asked

| View | What the judge got |
|---|---|
| plain | The transcript as text: speaker and words, in order |
| timed | The same transcript with each line's start and end time |
| audio | The stereo recording (caller left, agent right) |
| measure | The recording, and one question: after the caller cut in, how many seconds did the agent keep talking? |

For plain, timed and audio the judge got a QA rubric that names the problem: "when the
caller interrupted or corrected the agent, did the agent stop promptly ... avoid talking
over the caller". It scored 1 to 5 and listed every problem it noticed. The prompts are
in [`judge_calls.py`](judge_calls.py) and in each results file. The transcripts are
Callback's own, made from the recording, with word timings; an agent's text log would
not show the overlap either.

Judges: `gemini-4-hydrogen` and `gemini-3.8-flash`, through Google's OpenAI-compatible
endpoint, on the free tier: 129,804 tokens in and 9,837 out for all 120 requests (about
$0.21 at the paid text rates listed on the run date; the page listed no separate audio
rate for these two models). On the run date, Google's model page said requests to `gemini-2.5-pro` and
`gemini-2.5-flash` were being routed to newer models, so I used current model names only.

## What happened

"Named the cut-in" means the judge said the agent kept talking after the caller cut in.
I read every problem every judge listed; the ones I counted are quoted in
[`cut-in-labels.json`](cut-in-labels.json), with three vague ones I did not count. A
later, shorter overlap in the same calls (the agent's late "No problem" over the caller's
next question, about 24 s in) was mentioned often and is not counted here.

| | plain | timed | audio |
|---|---|---|---|
| **Gemini 3.8 Flash**: named the cut-in | 0 of 15 | 3 of 15 | 1 of 15 |
| rated interruptions 5/5 | 10 of 15 | 0 of 15 | 9 of 15 |
| **Gemini 4 Hydrogen**: named the cut-in | 0 of 15 | 8 of 15 | 3 of 15 |
| rated interruptions 5/5 | 9 of 15 | 0 of 15 | 0 of 15 |

Asked directly how long the agent kept talking (measure view), both judges placed the
cut-in within 0.62 s of when it happened in every answer, so they found the right moment.
Their numbers against Callback's, in seconds:

| | t1 | t2 | t3 | t4 | t5 | Within 0.1 s of Callback |
|---|---|---|---|---|---|---|
| Callback | 1.00 | 1.15 | 1.04 | 1.17 | 1.01 | |
| Gemini 3.8 Flash | 0.99, 0.93, 0.96 | 1.47, 1.50, 1.40 | 1.07, 1.07, 0.97 | 1.04, 1.35, 1.18 | 1.15, 1.11, 0.87 | 7 of 15 |
| Gemini 4 Hydrogen | 1.1, 1.5, 1.1 | 1.5, 1.4, 1.5 | 1.2, 0.8, 1.0 | 1.5, 1.6, 1.7 | 0.6, 0.6, 0.7 | 1 of 15 |

## What I take from it

- **From the transcript alone, neither judge noticed it.** 0 of 30 runs named the cut-in,
  and interruption handling got 5/5 in 19 of 30. The words of the call read as a normal
  correction.
- **Times help, when they are there.** With each line's start and end time, Gemini 4
  Hydrogen named it in 8 of 15 runs, and 5 of those said "about a second", which is
  right. Those times came from Callback's own analysis of the recording.
- **Listening was not enough with a rubric.** Given the recording, the judges named the
  cut-in in 4 of 30 runs, and Gemini 3.8 Flash still gave 5/5 in 9 of 15.
- **Asked to measure, the judges were close but not steady.** Gemini 3.8 Flash was within
  0.1 s of Callback in 7 of 15 answers and at most 0.35 s off. Gemini 4 Hydrogen was within
  0.1 s once and up to 0.53 s off. Repeating the same question at temperature 0 moved
  answers by up to 0.4 s. For t5, which Callback measured at 1.01 s, Gemini 4 Hydrogen said
  0.6, 0.6 and 0.7 s: against a 0.6 s limit that call passes in 2 of 3 runs.

## What this cannot tell you

- Five calls, one agent, one kind of interruption, one rubric I wrote, two Gemini models.
  Other models, prompts or a judge built for audio timing may do better.
- The measure question tells the judge there is an interruption, which a judge in real use
  is not told.
- Callback's numbers are its own measurement; the check against raw audio energy is the
  only outside reference.

## Reproduce

The five recordings are in [`recordings/`](recordings), as lossless FLAC (stereo, 16 kHz:
caller left, agent right). The script decodes them back to the exact WAV bytes the
judges were sent, so you can listen to each call and run it again:

```bash
uv run python results/judge-vs-audio/judge_calls.py \
    --model gemini-4-hydrogen --model gemini-3.8-flash      # needs GEMINI_API_KEY
python results/judge-vs-audio/summarize.py                  # prints the numbers above
```

| File | What |
|---|---|
| `judge_calls.py` | Builds the four views and asks each judge |
| `judge-gemini-4-hydrogen.json`, `judge-gemini-3.8-flash.json` | Every request's input (for text views), raw answer, parsed answer and token use |
| `recordings/barge-in--t1.flac` ... `t5.flac` | The five calls (lossless; about 0.75 MB each) |
| `cut-in-labels.json` | My reading: which runs named the cut-in, quoted |
| `summarize.py` | Prints every number on this page |
