# Business race: which local model can run my shop

I run Divine Tribe, an electronic hardware company (ineedhemp.com), and I wanted to know which local model should do my everyday work on my Mac. The agent tasks on the main Agent-12 board tell me who can edit files and fix code. They don't tell me who can work an inbox with three scams in it, fix a bad shipping address, or write a warranty reply that doesn't blame the customer. So I built a test out of my own jobs and ran every model through it.

This folder is the whole thing: the jobs, the mock world they run in, the graders, the tests that prove the graders, the runner, the blind judge, and the raw results from every run I published. It's a separate test from the easy and hard agent suites, so the scores here aren't comparable to the main board.

**Short version:** 8 local models, 36 jobs over two rounds, all on one M5 Mac with 128 GB. Qwen4-35B-A3B from Qwen's own FP8 weights, converted to MLX, won round 2 with 94.3. DaisyRose-27B, which won the 11/20 head-to-head on the main board and was my daily model, came 5th with 86.7 and took about 7 times as long, so I retired it on 12/9.

Video: [https://youtu.be/1SsXcPZ0HgQ](https://youtu.be/1SsXcPZ0HgQ)
Full write-up with method and limits: [https://nicedreamzwholesale.com/2026/12/10/best-local-llm-128gb-mac-qwen4-vs-inkling-2-mini-vs-daisyrose/](https://nicedreamzwholesale.com/2026/12/10/best-local-llm-128gb-mac-qwen4-vs-inkling-2-mini-vs-daisyrose/)

## What it is

36 small-business jobs in two rounds, run against a fake copy of my shop:

- an email inbox (round 2 has 40 emails with three scams and a customer who cancels and then un-cancels the next morning)
- a WooCommerce store (orders, invoices, coupons, stock, prices)
- SMS to customers
- suppliers and purchase orders
- the website (pages, SEO fields)
- shipping (labels, address fixes, holds, scan forms, tracking)
- vision (photos of packing slips and a packing table, a dense supplier invoice, a before/after page screenshot)
- writing (customer replies, product pages, ad sets, a supplier email, a short comedy scene)

Round 1 is 20 jobs (13 tool jobs, 4 vision, 3 writing). Round 2 is 16 harder ones (8 long tool jobs of 10 to 30 steps, 3 vision, 5 writing).

Every tool is a mock that only records what the model did. Nothing in here can reach a real mailbox, phone, store, carrier or website, and every customer, supplier, email address and phone number in the mock world is made up. The supplier names were swapped for made-up ones after the runs, in the tasks and the transcripts alike, and every published job was re-graded from its transcript afterwards to check the scores didn't move (188 of 188 matched).

## Results

### Round 1 (20 jobs)

| Model | Final | Code checks | Jobs fully passed | Writing (judge, 0 to 10) | Time |
|---|---|---|---|---|---|
| Qwen4-35B-A3B 8-bit (group size 32) | 97.33% | 99.17% | 19/20 | 7.0 | 11.2 min |
| DaisyRose-27B bf16 | 96.88% | 100.00% | 20/20 | 5.83 | 64.7 min |
| Inkling 2 Mini (as shipped) | 93.63% | 96.25% | 19/20 | 4.0 | 22.4 min |

Round 1 was close to a tie, and DaisyRose was the only model to pass every code check. So I built round 2.

### Round 2 (16 harder jobs), final 8 model ranking

| Rank | Model | Final | Code checks | Jobs fully passed | Writing (judge) | Time | Peak memory |
|---|---|---|---|---|---|---|---|
| 1 | Qwen4-35B-A3B official FP8, converted to MLX mxfp8 | 94.30% | 99.22% | 15/16 | 7.5 | 39.0 min | 61.0 GB |
| 2 | Qwen4-35B-A3B 8-bit (group size 32) | 91.41% | 97.35% | 13/16 | 7.0 | 36.8 min | 67.1 GB |
| 3 | Qwen4-35B-A3B 8-bit with MTP | 91.36% | 97.20% | 13/16 | 7.0 | 34.0 min | 64.6 GB |
| 4 | Qwen4-35B-A3B 6-bit | 89.47% | 96.72% | 13/16 | 6.4 | 36.3 min | 48.6 GB |
| 5 | DaisyRose-27B bf16 | 86.66% | 97.16% | 13/16 | 5.2 | 275.1 min | 59.1 GB |
| 6 | Qwen4-35B-A3B uncensored (OBLITERATED) 8-bit | 85.66% | 92.66% | 13/16 | 6.8 | 44.8 min | 67.6 GB |
| 7 | Inkling 2 Mini (as shipped) | 84.78% | 95.94% | 12/16 | 4.9 | 81.8 min | 32.6 GB |
| 8 | Qwen4-35B-A3B 4-bit | 80.72% | 88.62% | 12/16 | 6.1 | 63.0 min | 35.6 GB |

Every number above comes from `runs/*/results.json` (code checks, passes, time, peak memory) and `judge/leaderboard.json` / `judge2/leaderboard.json` (final score and writing average).

DaisyRose and Inkling 2 Mini are both good models. DaisyRose was the most careful on several of the long tool jobs and was perfect on the tracking reconciliation and the three-supplier reorder, where some Qwen4 builds slipped. Inkling 2 Mini was the only one of the original three to go perfect on the end-of-day shipping run. Thanks to RadixArk and Thinking Machines for releasing them, and to the Qwen team for shipping FP8 weights. Qwen4 won here on writing and speed, on my jobs, on my Mac.

## How each model was run

- MLX on an M5 Mac with 128 GB of unified memory, through mlx-vlm.
- The highest precision that fits in 128 GB: DaisyRose at full bf16, Qwen4 at 8-bit or better for the main runs, Inkling 2 Mini as its maker ships it (mixed NVFP4/MXFP8). The 6-bit and 4-bit Qwen4 builds are there to see what precision costs.
- The maker's top reasoning setting: `reasoning_effort` xhigh for Qwen4 and DaisyRose, 0.99 for Inkling 2 Mini.
- The model's own chat template, tools passed the standard `tools=` way, and sampling from the model's own `generation_config.json`. Qwen4 has no Jinja template, so its prompts come from Qwen's own `Qwen4ChatEncoder` and its replies are parsed with Qwen's own parser.
- Tool calls parsed by mlx-vlm's parser for that model's template, with a generic `<tool_call>` parser as fallback.
- The same caps for everyone: 32,768 tokens for a single answer, 16,384 per tool turn, 30 turns per job, 160,000 generated tokens per job, and a stop if the exact same tool calls repeat 4 rounds in a row.
- Identical tasks, prompts, images and seeds for every model. A crash on one job scores 0 for that job and the run keeps going.

## How grading works

- **Code gates.** Tool and vision jobs are graded by plain code against the written policy, by checking the end state of the mock world (orders, replies, labels, SMS, purchase orders). Some checks are gates: answer a scam or refund the wrong order and the whole job is capped at 25%.
- **Selftests prove the graders.** Before any model ran, every grader had to give a scripted perfect answer 100% and a scripted sloppy answer under 75%. `selftest_biz.py` and `selftest_biz2.py` do this.
- **Blind judge for writing.** Writing jobs get code checks for the hard rules (facts, word limits, banned words) plus a judge. The judge sees every model's answer to the same job side by side, with the order shuffled and fresh labels each pass, model names scrubbed from the text, and scores each one 0 to 10 against a written rubric. The label to model map is saved in `label_map.json` and never goes into a prompt.
- **2 passes.** Each writing job is judged twice with a different shuffle, and the two scores are averaged.
- **Weights.** A writing job's score is 50% code and 50% judge in round 1, and 30% code and 70% judge in round 2. Every other job is code only.
- **The judge model.** The published results used Claude Opus 5.5 through the `claude` CLI. You can swap in any judge command.

## What changed after the race

Qwen4-35B-A3B (the FP8 to MLX build) took the daily slot on 12/9 and DaisyRose-27B was retired the same day. The row is in [RETIRED.md](../../RETIRED.md). The 11/20 DaisyRose vs Qwen3.8 challenge stays on the main board as history: DaisyRose did win that one, it just lost this one.

## Run it yourself

Run everything from this folder (`cd suites/business`). Needs Python 3.9+ and Pillow for the harness. Real model runs need an Apple silicon Mac with `mlx`, `mlx-vlm` and `transformers`.

```
pip install -r requirements.txt

# prove the graders (no model needed)
python selftest_biz.py
python selftest_biz2.py

# plumbing test: a stub "model" replays the scripted perfect answers through the real loop, parser, tools and graders
python race.py --stub --name stub-smoke --runs-dir /tmp/race-smoke
python race.py --stub --name stub-smoke-r2 --suite biz2 --runs-dir /tmp/race-smoke

# a real run, round 2
python race.py --model-path /path/to/mlx-model --name my-model-r2 --suite biz2 --reasoning-effort xhigh

# judge the writing jobs across several runs (writes judge2/)
python judge.py --suite biz2 --runs my-model-r2 other-model-r2 --passes 2
python judge.py --suite biz2 --runs my-model-r2 other-model-r2 --judge-cmd "your-judge-command"
```

Options and environment variables:

- `--python` or `RACE_PYTHON`: the Python that has mlx-vlm installed, used for the model worker. Defaults to the one running `race.py`.
- `--runs-dir`: where run folders go. Defaults to `./runs`.
- `--judge-cmd` or `JUDGE_CMD`: any command that reads the judge prompt on stdin and prints a reply with the JSON verdict. Defaults to `claude -p --model opus`.
- `QWEN4_REF_DIR`: the original Qwen4 Hugging Face snapshot. Qwen4 MLX conversions don't carry Qwen's own processor files, so the runner loads them from there. If unset it searches your Hugging Face cache (`HF_HUB_CACHE` or `HF_HOME`).
- `RACE_BIGJOB_CMD` and `RACE_MEM_CLIENT_DIR`: optional hooks I use on my own Mac to pause other GPU work and reserve memory before a run. Leave them unset and they do nothing.

Runs are resumable: jobs already in `runs/NAME/raw.jsonl` are skipped. The task inputs in `tasks/` and `tasks2/` are already built, so every run sees the exact same bytes I used. The image renderer uses macOS system fonts if you ever rebuild them.

## What's in here

- `suite_biz.py`, `suite_biz2.py`: the jobs, the mock world, the tools and the graders for round 1 and round 2
- `selftest_biz.py`, `selftest_biz2.py`: scripted perfect and sloppy answers that prove every grader
- `race.py`: runs one model through a suite
- `judge.py`: the blind writing judge
- `tasks/`, `tasks2/`: the built task files and images
- `runs/<name>/results.json`, `raw.jsonl`: per-run scores and full transcripts for every published run
- `judge/`, `judge2/`: judge verdicts, leaderboards and label maps for round 1 and round 2

## Honest limits

- One run per model per round. Sampling is seeded, but I didn't repeat runs, so small gaps (like 91.41 vs 91.36) are a tie.
- A small writing sample: 3 writing jobs in round 1 and 5 in round 2.
- One judge model. A different judge could rank the writing differently.
- A custom suite built from my own business. It tells you which model does my kind of work best. It isn't a general leaderboard.
- One machine. Times and speeds are from my M5 Mac and will be different on yours.

MIT, same as the rest of Agent-12.
