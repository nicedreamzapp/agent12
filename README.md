# Agent-12 — the local agent leaderboard

<a id="what"></a>
<picture><source media="(max-width: 610px), (min-width: 768px) and (max-width: 895px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s01-banner-m.svg"><source media="(max-width: 1149px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s01-banner-mid.svg"><img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s01-banner.svg" width="100%" alt="01. What it measures. Which model can actually be your agent on your own hardware"></picture>
<picture><source media="(max-width: 610px), (min-width: 768px) and (max-width: 895px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s01-r1-m.svg"><source media="(max-width: 1149px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s01-r1-mid.svg"><img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s01-r1.svg" width="100%" alt="20 real agent tasks. 12 + 8 easy and hard tasks. ~550 token reference harness."></picture>

**Which model can actually be your agent on your own hardware?**

Not "which model scores highest on trivia" — which model, running locally on a
machine you can buy, will reliably create the file, fix the bug, rename the
function, and delete the *right* backup. Agent-12 measures that by making
models DO real agent tasks in a sandbox, judged by the filesystem, never by
their prose.

**In one sentence:** Agent-12 runs local LLMs through 20 real agent tasks
(12 easy, 8 hard) in throwaway sandboxes and scores each one by checking the
files the model left behind.

<img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s01-rule.svg" width="100%" alt="">


<a id="board"></a>
<picture><source media="(max-width: 610px), (min-width: 768px) and (max-width: 895px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s02-banner-m.svg"><source media="(max-width: 1149px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s02-banner-mid.svg"><img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s02-banner.svg" width="100%" alt="02. The scoreboard. Local models on one Apple M5, 128 GB"></picture>
<picture><source media="(max-width: 610px), (min-width: 768px) and (max-width: 895px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/main/assets/readme/s02-r1-1226-m.svg"><source media="(max-width: 1149px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/main/assets/readme/s02-r1-1226-mid.svg"><img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/main/assets/readme/s02-r1-1226.svg" width="100%" alt="94.0 Qwen4 35B-A3B, current pick. 85.0 Agent-Venus, 12/25 race. 82.0 Muse Glimmer 1.5, 12/25 race."></picture>

**Current pick: Qwen4 35B-A3B** (Qwen's official FP8 weights converted to MLX mxfp8), on one Apple M5 with 128 GB, offline.
It won the 12/8 [business race](suites/business/) with 94.3 and held its spot on 12/25 against two new challengers.
Every number below comes from the result files in this repo, the same ones [`build_site.py`](build_site.py) renders into the [live board](https://nicedreamzapp.github.io/agent12/).

**Christmas race, 2026-12-25** (business suite round 2: 16 hard shop jobs, code-graded, writing judged blind, all four runs judged together):

| # | Model | Final | Jobs passed | Writing (0-10) | Time | What happened |
|---|---|---|---|---|---|---|
| 1 | Qwen4 35B-A3B, FP8 to MLX mxfp8 (current pick) | **94.0** | 15/16 | 7.3 | 39.0 min | Every multi-step tool job fully right |
| 2 | Qwen4 35B-A3B, MLX 8-bit | 91.6 | 13/16 | 7.1 | 36.8 min | Same model, plain 8-bit build |
| 3 | Agent-Venus 35B-A3B, MLX 8-bit (Qwen4 fine-tune for tool work) | 85.0 | 13/16 | 5.2 | 27.3 min | Wholesale invoice $13.50 low ($2,369.25 vs $2,382.75), lost points on 3 tool jobs |
| 4 | Muse Glimmer 1.5 30B, MLX bf16 | 82.0 | 12/16 | 5.4 | 118.6 min | Reported $834.50 on a $900 reorder budget, actually placed the same two orders twice: $1,669 |

Judge verdicts and per-job scores: [`suites/business/judge_xmas/`](suites/business/judge_xmas/), [`runs/venus-r2`](suites/business/runs/venus-r2/results.json), [`runs/glimmer-r2`](suites/business/runs/glimmer-r2/results.json).

**History: agent coding suites** (the original easy and hard tables, run 2026-08-10 to 2026-09-19; Qwen4 has not been through these two suites yet):

| Model (all on one Apple M5, 128 GB, except the cloud row) | run | easy | hard |
|---|---|---|---|
| Qwen3.6-35B-A3B (MLX 8-bit) | 2026-08-10 | 12/12 in 64.2s | 8/8 in 125.2s |
| Qwen3-Coder-30B-A3B (MLX 8-bit), retired | 2026-08-10 | 12/12 in 42.6s | 7/8 in 391.5s |
| Gemma 4 31B (MLX 4-bit) | 2026-08-10 | 11/12 in 92.1s | 8/8 in 347.9s |
| Qwen3.8-27B (MLX 8-bit) + DFlash 2 drafter | 2026-09-19 | 12/12 in 122.0s | 7/8 in 401.4s |
| DeepSeek V4 Flash (2-bit, ds4.c) | 2026-08-10 | 12/12 in 203.2s | 8/8 in 550.8s |
| Claude Sonnet 5 (cloud reference, same engine) | 2026-08-10 | 12/12 in 122.0s | 8/8 in 131.0s |

A side bench has models write one HTML file that a script then plays in a
headless browser. Qwen3.8-27B's Breakout passed ([writeup](writeups/visual_showdown_2026-09-19.md)):

<img src="results/breakout/qwen3.8-27b-dflash-medium_shots/play_005.png" alt="Breakout written by Qwen3.8-27B, captured by the judge" width="420">

**Watch the races:** every public race and test video is on the board's [video wall](https://nicedreamzapp.github.io/agent12/videos/), newest first:
[Night Shift at H1](https://youtu.be/LPicvNwKHkI), the 12/25 race (2026-12-26, [write-up](https://nicedreamzwholesale.com/software/local-ai-models/#night-shift)) ·
[Best Local LLM for Mac? My Go-To AI Lost to Qwen4 35B](https://youtu.be/1SsXcPZ0HgQ) (2026-12-10) ·
[Qwen 3.8 27B vs DaisyRose: The Vault Job](https://youtu.be/jyqRrlovQU0) (2026-11-21) ·
[Which Local AI Should Drive Your Browser?](https://youtu.be/5SbBq7JD0WE) and [Gemma 4 vs Qwen 3.8, 4 tabs at once](https://youtu.be/Ad5R3Wceskk) (2026-09-17) ·
[HumanEval on a MacBook, 81.7%](https://youtu.be/muq7VdgxqRk) and [Qwen3-Coder 30B coding agent](https://youtu.be/ychzIurJW34) (2026-04-29).

**Run the current pick:** every model on this board plugs straight into
[Claude Code Local](https://github.com/nicedreamzapp/claude-code-local) — Claude Code,
100% on-device on Apple Silicon. Live board: [nicedreamzapp.github.io/agent12](https://nicedreamzapp.github.io/agent12/).
MLX builds of the fighters: [huggingface.co/divinetribe](https://huggingface.co/divinetribe).

**2026-12-25:** Christmas race on the business suite. Agent-Venus 35B-A3B (a Qwen4 fine-tune for multi-step tool work) scored 85.0 and Muse Glimmer 1.5 30B scored 82.0; Qwen4 35B-A3B mxfp8 held its spot with 94.0 and got every multi-step tool job right. Glimmer's reorder report said $834.50 on a $900 budget while it had placed the same two purchase orders twice ($1,669), which is why every job here is graded on what the model actually did, not what it says. Video: [Night Shift at H1](https://youtu.be/LPicvNwKHkI). Write-up: [local AI models](https://nicedreamzwholesale.com/software/local-ai-models/#night-shift).

**2026-12-09:** New separate suite, the [business race](suites/business/): 8 local models on 36 jobs from running my shop (inbox with scams, orders, shipping, suppliers, photos of paperwork, customer writing), code-graded plus a blind judge for the writing. Qwen4-35B-A3B from Qwen's FP8 weights converted to MLX won with 94.3; DaisyRose-27B came 5th with 86.7 and was retired.

**2026-09-19:** Qwen3.8-27B (8-bit) rerun with the DFlash 2 drafter: 12/12 easy and 7/8 hard at roughly 3x the speed of the plain run, still about 3x slower than Qwen3.6-35B-A3B (see `writeups/qwen38_dflash_rerun.md`).

**2026-08-22:** Qwen3.8-27B (8-bit) joins the local table from its own runs (see `writeups/qwen38_vs_qwen36.md`). Muse Glimmer 30B and Nemotron 3 Nano Omni appear in a separate **vendor-reported** section with their publishers' own numbers, credited and linked, until they get a real Agent-12 run.

<img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s02-rule.svg" width="100%" alt="">


<a id="method"></a>
<picture><source media="(max-width: 610px), (min-width: 768px) and (max-width: 895px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s03-banner-m.svg"><source media="(max-width: 1149px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s03-banner-mid.svg"><img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s03-banner.svg" width="100%" alt="03. How it is judged. What makes this benchmark different"></picture>
<picture><source media="(max-width: 610px), (min-width: 768px) and (max-width: 895px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s03-r1-m.svg"><source media="(max-width: 1149px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s03-r1-mid.svg"><img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s03-r1.svg" width="100%" alt="Consumer hardware. Every local row ran on one machine you can put on a desk. Harness included. The harness is part of the experiment. Judges validated. Each judge is tested before it judges."></picture>

1. **It runs on consumer hardware.** Every local row on the scoreboard was
   produced on a single Apple-silicon machine you can put on a desk. Rows
   report score, wall-clock seconds, and the hardware that produced them.
2. **The harness is part of the experiment.** The same model can score 12/12
   in a lean, per-model-tuned harness and spiral for an hour inside a heavy
   one (7,800-token system prompt, 66 tools). Most benchmarks hide this
   variable; Agent-12 controls it. The reference harness is a ~550-token
   native terminal engine with per-model tool-call dialects; any other
   harness can be plugged in through the `command` adapter and labeled as
   its own row.
3. **Every judge is validated before it judges.** `validate_judges.py` runs a
   known-good reference solution (must pass) and a plausible known-bad
   attempt (must fail) against every task's judge. A judge that fails either
   direction fails the gate with a non-zero exit. The runner does not re-check
   this itself, so run the gate first. This gate has already caught one of our own
   judges demanding behavior that contradicted its own task spec.

### The suites

- **easy (12 tasks)** — everyday agent work: create/run a file, fix a failing
  test, rename across files, extract a config value, precise edits, tricky
  escapes, counting, CSV summing, deleting exactly the right file.
- **hard (8 tasks)** — reasoning under spec pressure: interval merging with
  edge cases, multi-bug debugging with a hash-pinned test file, an LRU+TTL
  cache, CSV parsing with the csv module banned, lexicographic toposort,
  timestamp normalization, a 10-rule validation gauntlet, and a cache-key
  collision hidden behind a red herring.

Anti-cheat: tasks that ship a test file pin its hash — editing the test
scores zero. Judges run the model's artifacts in a fresh subprocess.

<img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s03-rule.svg" width="100%" alt="">


<a id="run"></a>
<picture><source media="(max-width: 610px), (min-width: 768px) and (max-width: 895px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s04-banner-m.svg"><source media="(max-width: 1149px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s04-banner-mid.svg"><img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s04-banner.svg" width="100%" alt="04. Running it. Python 3.10 or newer"></picture>
<picture><source media="(max-width: 610px), (min-width: 768px) and (max-width: 895px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s04-r1-m.svg"><source media="(max-width: 1149px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s04-r1-mid.svg"><img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s04-r1.svg" width="100%" alt="Validate first. Step 1 works from a fresh clone with no installs. Any agent CLI. Step 3 plugs in any agent through the command adapter."></picture>

Requires Python 3.10+. The judges execute the agent's solution with the
interpreter that runs the harness, so on 3.9 (the system `python3` on
macOS) a correct answer using `list[str] | None` is scored as a failure.
`validate_judges.py` refuses to run below 3.10; override deliberately with
`AGENT12_MIN_PYTHON`. Every run records its interpreter in the results.

```bash
# 1. validate the judges (required — the runner assumes this passed)
python3 validate_judges.py

# 2. run a configured model through the reference engine (needs Anvil, see below)
python3 runner.py --suite easy --model qwen3-coder-30b --run qwen30_easy
python3 runner.py --suite hard --model qwen3-coder-30b --run qwen30_hard

# 3. or plug in ANY agent CLI (it gets the same sandboxes and judges)
AGENT12_CMD='your-agent --print {prompt}' AGENT12_MODEL_LABEL='your-model' \
  python3 runner.py --suite easy --adapter command --run yours_easy
```

Step 1 works from a fresh clone with no installs. Step 3 works with any agent
CLI. Step 2 needs the Anvil engine (`agent.py`), which is **not in this repo**:
[`adapters/anvil.py`](adapters/anvil.py) imports it from `AGENT12_ENGINE_DIR`,
plus MLX on Apple silicon and the weights in [`configs/models.json`](configs/models.json).
The visual benches need `websocket-client` and Brave at its macOS path.
`run_task.sh`, `glimmer_night.sh` and `lyric_ab.py` hard-code paths on Matt's
machine and will not run elsewhere as-is.

Discipline: temperature 0, fixed step/token caps per suite, fresh sandbox and
fresh conversation per task, one variable moved per comparison.

<img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s04-rule.svg" width="100%" alt="">


<a id="credits"></a>
<picture><source media="(max-width: 610px), (min-width: 768px) and (max-width: 895px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s05-banner-m.svg"><source media="(max-width: 1149px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s05-banner-mid.svg"><img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s05-banner.svg" width="100%" alt="05. Built, limits and credits. What is mine, what is not, who helped"></picture>
<picture><source media="(max-width: 610px), (min-width: 768px) and (max-width: 895px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s05-r1-m.svg"><source media="(max-width: 1149px)" srcset="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s05-r1-mid.svg"><img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s05-r1.svg" width="100%" alt="Filesystem judges. Each task has a judge plus known-good and known-bad solutions. Small sample. 20 tasks, repeat runs can differ by one."></picture>

- [`runner.py`](runner.py): one model, one suite, a fresh sandbox per task.
- [`adapters/`](adapters/): [`anvil.py`](adapters/anvil.py), [`anvil_dflash.py`](adapters/anvil_dflash.py)
  and [`command.py`](adapters/command.py), so any harness can be plugged in.
- [`tasks/easy.py`](tasks/easy.py), [`tasks/hard.py`](tasks/hard.py): 20 tasks, each with a filesystem judge plus known-good and known-bad solutions.
- [`validate_judges.py`](validate_judges.py): the gate that tests every judge before it scores a model.
- [`build_site.py`](build_site.py): renders `results/` into the board at [`docs/index.html`](docs/index.html).
- [`furball_bench.py`](furball_bench.py), [`showdown.py`](showdown.py): the visual benches.
- [`METHODOLOGY.md`](METHODOLOGY.md), [`CONTAMINATION.md`](CONTAMINATION.md), [`writeups/`](writeups/).

The Python floor in [`envcheck.py`](envcheck.py) is from [@galashko](https://github.com/galashko).
Upstream, not built here: the models, MLX and mlx-lm, mlx-dspark and the
DFlash 2 drafter, ds4.c, and Brave.

### Known limits

- The Anvil engine is outside this repo, so model rows cannot be reproduced from this clone alone.
- The held-out pool in [CONTAMINATION.md](CONTAMINATION.md) is private and `build_site.py` does
  not render its contamination flag yet. Board scores come from the 20 public tasks.
- 20 tasks is a small sample. Repeat runs can differ by one task (the `_s2`..`_s4` files in `results/`).

### Docs

- [METHODOLOGY.md](METHODOLOGY.md) — how scoring, judging, and validation work
- [CONTAMINATION.md](CONTAMINATION.md) — public vs held-out tasks, rotation policy

### Report a result or a problem

Ran it on your own hardware, or think a judge got something wrong? Open an [issue](https://github.com/nicedreamzapp/agent12/issues/new) with your chip, RAM, serving stack, model and score. Independent runs are what make the table worth trusting ([#5](https://github.com/nicedreamzapp/agent12/issues/5)).

### Contributors

- [@galashko](https://github.com/galashko) reproduced the Qwen3.6-35B numbers on an M5 Max with a different serving stack ([#1](https://github.com/nicedreamzapp/agent12/issues/1)), found that the judge failed correct code on Python 3.9, and fixed it: runs now record the interpreter and judge validation refuses anything below 3.10 ([#2](https://github.com/nicedreamzapp/agent12/pull/2)).

### License

MIT.

<img src="https://raw.githubusercontent.com/nicedreamzapp/agent12/22c67283a9463411c5098c78baca57c7f63250c3/assets/readme/s05-rule.svg" width="100%" alt="">


## Business race

Which local model can actually run a small shop? 36 jobs from my own business against a mock store, inbox, carrier and supplier set, graded by code on the end state, with a blind judge for the writing. Round 2 ranking (final score): Qwen4-35B-A3B FP8 to MLX 94.3, Qwen4 8-bit 91.4, Qwen4 8-bit with MTP 91.4, Qwen4 6-bit 89.5, DaisyRose-27B bf16 86.7, Qwen4 uncensored 85.7, Inkling 2 Mini 84.8, Qwen4 4-bit 80.7. Harness, graders, selftests, raw transcripts and judge verdicts: [suites/business](suites/business/). It's a separate test, so it isn't comparable to the easy and hard tables.

Video: [https://youtu.be/1SsXcPZ0HgQ](https://youtu.be/1SsXcPZ0HgQ)

**12/25 rematch:** two new models ran the same 16 round 2 jobs against Qwen4's answers, all four judged together: Qwen4 FP8 to MLX 94.0, Qwen4 8-bit 91.6, Agent-Venus 85.0, Muse Glimmer 1.5 30B 82.0. Qwen4 FP8 to MLX stays the current pick. Results only: [suites/business/judge_xmas](suites/business/judge_xmas/). Video: [https://youtu.be/LPicvNwKHkI](https://youtu.be/LPicvNwKHkI)
Write-up: [https://nicedreamzwholesale.com/software/local-ai-models/#night-shift](https://nicedreamzwholesale.com/software/local-ai-models/#night-shift)
Full write-up with method and limits: [https://nicedreamzwholesale.com/2026/12/10/best-local-llm-128gb-mac-qwen4-vs-inkling-2-mini-vs-daisyrose/](https://nicedreamzwholesale.com/2026/12/10/best-local-llm-128gb-mac-qwen4-vs-inkling-2-mini-vs-daisyrose/)

## Retired models

Every model we tested and deleted, and what beat it: [RETIRED.md](RETIRED.md). The model janitor keeps it current.

<!-- ND-MORE:START -->

---

### More from Nice Dreamz LLC

This project is one of many open source tools, apps and hardware builds from Nice Dreamz LLC.

**[See every project and app →](https://nicedreamzwholesale.com/software/)** · [Local AI models](https://nicedreamzwholesale.com/software/local-ai-models/) · [Work with me](https://nicedreamzwholesale.com/software/work-with-me/) · [claude-code-local](https://github.com/nicedreamzapp/claude-code-local)

<!-- ND-MORE:END -->
