#!/usr/bin/env python3
"""Build site/index.html from results/*.json + site/meta.json.

site/meta.json maps a scoreboard row key to its display info and which
result runs feed it:

  {
    "hardware_default": "Apple M5, 128 GB unified memory",
    "rows": {
      "qwen3-coder-30b": {
        "display": "Qwen3-Coder-30B-A3B (MLX 8-bit)",
        "params": "30B MoE (3B active)",
        "tok_s": 68,
        "easy": "qwen30_easy_v1",
        "hard": "qwen30_hard_v1",
        "kind": "local"
      },
      ...
    }
  }

kind: "local" | "cloud" — cloud rows render in a labeled reference section.
"""
import html
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
SITE = HERE / "site"
OUT = HERE / "docs"
CHALLENGES = HERE / "challenges"  # one JSON per head-to-head, written by model-challenge (11/20)
BUSINESS = HERE / "suites" / "business"  # the business race (12/09): judge2/leaderboard.json + runs/*/results.json


def load_run(name):
    p = RESULTS / f"{name}.json"
    if not name or not p.exists():
        return None
    d = json.loads(p.read_text())
    total = round(sum(t["seconds"] for t in d["tasks"].values()), 1)
    return {"score": d["score"], "seconds": total, "run": name,
            "version": d.get("harness_version", "pre-1.0")}


def cellpair(run):
    if not run:
        return '<td class="na">—</td><td class="na">—</td>'
    p, n = run["score"].split("/")
    cls = "gold" if p == n else ""
    return (f'<td class="score {cls}">{run["score"]}</td>'
            f'<td class="secs">{run["seconds"]}s</td>')


def build():
    meta = json.loads((SITE / "meta.json").read_text())
    hw = meta.get("hardware_default", "")
    local_rows, cloud_rows = [], []
    for key, row in meta["rows"].items():
        easy, hard = load_run(row.get("easy")), load_run(row.get("hard"))
        tok = row.get("tok_s")
        tr = (f'<tr><td class="model">{html.escape(row["display"])}'
              f'<span class="params">{html.escape(row.get("params", ""))}</span></td>'
              + cellpair(easy) + cellpair(hard)
              + f'<td class="secs">{tok if tok else "—"}</td>'
              + f'<td class="hw">{html.escape(row.get("hardware", hw))}</td></tr>')
        (cloud_rows if row.get("kind") == "cloud" else local_rows).append(tr)

    reported_rows = []
    for r in meta.get("reported", []):
        reported_rows.append(
            f'<tr><td class="model">{html.escape(r["display"])}'
            f'<span class="params">{html.escape(r.get("params", ""))}</span></td>'
            f'<td>{html.escape(r["scores"])}</td>'
            f'<td><a href="{html.escape(r["url"])}">{html.escape(r["source"])}</a></td>'
            f'<td class="hw">{html.escape(r.get("status", ""))}</td></tr>')
    challenge_rows = []
    for f in sorted(CHALLENGES.glob("*.json"), reverse=True) if CHALLENGES.exists() else []:
        c = json.loads(f.read_text())
        sc = c["scores"]
        cats = " · ".join("%s %.0f / %.0f" % (k, sc["newcomer"]["categories"].get(k, 0), v)
                          for k, v in sc["rival"]["categories"].items())
        win = {"newcomer": c["newcomer"], "rival": c["rival"]}.get(c["winner"], "tie")
        challenge_rows.append(
            f'<tr><td>{html.escape(c["date"][:10])}</td>'
            f'<td class="model">{html.escape(c["newcomer"])}<span class="params">vs {html.escape(c["rival"])}</span></td>'
            f'<td>{sc["newcomer"]["overall"]:.1f} / {sc["rival"]["overall"]:.1f}</td>'
            f'<td class="hw">{html.escape(cats)}</td>'
            f'<td><strong>{html.escape(win.split("/")[-1])}</strong><span class="params">{html.escape(c.get("why", ""))}</span></td></tr>')
    business_rows = []
    br = meta.get("business_race", {})
    lb_path = BUSINESS / "judge2" / "leaderboard.json"
    if br and lb_path.exists():
        lb = json.loads(lb_path.read_text())
        ranked = sorted((n for n in br["rows"] if n in lb), key=lambda n: -lb[n]["final_pct"])
        for i, name in enumerate(ranked, 1):
            res = json.loads((BUSINESS / "runs" / name / "results.json").read_text())
            peak = max([j.get("peak_gb") or 0 for j in res.get("jobs", [])] or [0])
            business_rows.append(
                f'<tr><td>{i}</td><td class="model">{html.escape(br["rows"][name])}</td>'
                f'<td class="score{" gold" if i == 1 else ""}">{lb[name]["final_pct"]:.1f}</td>'
                f'<td class="secs">{res["score_pct"]:.1f}%</td>'
                f'<td class="secs">{res["passed"]}/{res["jobs_total"]}</td>'
                f'<td class="secs">{lb[name]["taste_judge_avg"]:.1f}</td>'
                f'<td class="secs">{res["total_secs"] / 60:.1f} min</td>'
                f'<td class="secs">{peak:.1f} GB</td></tr>')
    page = TEMPLATE.replace("{{REPORTED_ROWS}}", "\n".join(reported_rows))
    page = page.replace("{{BUSINESS_ROWS}}", "\n".join(business_rows) or '<tr><td colspan="8">No business race results yet.</td></tr>')
    page = page.replace("{{BUSINESS_DOC}}", html.escape(br.get("doc", "")))
    page = page.replace("{{CHALLENGE_ROWS}}", "\n".join(challenge_rows) or '<tr><td colspan="5">No head-to-heads yet.</td></tr>')
    page = page.replace("{{LOCAL_ROWS}}", "\n".join(local_rows))
    page = page.replace("{{CLOUD_ROWS}}", "\n".join(cloud_rows))
    page = page.replace("{{UPDATED}}", meta.get("updated", ""))
    (OUT / "index.html").write_text(page)
    print(f"wrote {OUT / 'index.html'} ({len(local_rows)} local rows, {len(cloud_rows)} cloud)")


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Agent-12 — the local agent leaderboard</title>
<style>
  :root {
    --bg: #f7f6f3; --panel: #ffffff; --ink: #1a1e24; --sub: #5b6472;
    --line: #e3e1db; --gold: #0b7a3e; --accent: #b4530a;
  }
  @media (prefers-color-scheme: dark) {
    :root { --bg: #12151a; --panel: #1a1f27; --ink: #e8e6e1; --sub: #97a0ad;
            --line: #2a313b; --gold: #4cc47e; --accent: #e88a3a; }
  }
  * { box-sizing: border-box; margin: 0; }
  body { background: var(--bg); color: var(--ink);
         font: 16px/1.55 -apple-system, "Segoe UI", Roboto, sans-serif;
         padding: 2.5rem 1rem 4rem; }
  main { max-width: 980px; margin: 0 auto; }
  h1 { font-size: 1.9rem; letter-spacing: -0.02em; }
  .tag { color: var(--sub); margin: .4rem 0 2rem; max-width: 46rem; }
  h2 { font-size: 1.05rem; margin: 2.2rem 0 .6rem; color: var(--sub);
       text-transform: uppercase; letter-spacing: .08em; font-weight: 600; }
  .tablewrap { overflow-x: auto; background: var(--panel); border: 1px solid var(--line);
               border-radius: 10px; }
  table { border-collapse: collapse; width: 100%; min-width: 780px; }
  th, td { padding: .65rem .9rem; text-align: left; border-top: 1px solid var(--line);
           white-space: nowrap; }
  thead th { border-top: none; color: var(--sub); font-size: .78rem;
             text-transform: uppercase; letter-spacing: .06em; }
  td.model { font-weight: 600; }
  .params { display: block; font-weight: 400; font-size: .78rem; color: var(--sub); }
  td.score { font-variant-numeric: tabular-nums; font-weight: 700; }
  td.score.gold { color: var(--gold); }
  td.secs { font-variant-numeric: tabular-nums; color: var(--sub); }
  td.hw { color: var(--sub); font-size: .85rem; white-space: normal; }
  td.na { color: var(--line); }
  .foot { margin-top: 2.2rem; color: var(--sub); font-size: .9rem; max-width: 46rem; }
  .foot a { color: var(--accent); }
  .rules { margin-top: 1rem; padding-left: 1.2rem; }
  .rules li { margin: .35rem 0; }
</style>
</head>
<body>
<main>
  <h1>Agent-12 <span style="color:var(--sub); font-weight:400;">— the local agent leaderboard</span></h1>
  <p class="tag">Which model can actually be your agent on your own hardware?
  Measured by doing real agent tasks in a sandboxed working directory —
  judged by the filesystem, never by the model's prose. Temperature 0, fixed
  caps, fresh sandbox per task, one variable moved per comparison.</p>

  <h2>Local models</h2>
  <p class="tag">Measured in Agent-12's own reference harness (Anvil, a ~550-token native
  terminal engine with per-model tool-call dialects) — <b>not inside Claude Code</b>. The same
  model inside Claude Code as installed scores and times differently, because that harness
  sends far more tool tokens per turn; the harness is held fixed here so models can be
  compared with each other. See <a href="https://github.com/nicedreamzapp/agent12/blob/main/METHODOLOGY.md">METHODOLOGY</a>
  and the measured gap in <a href="https://github.com/nicedreamzapp/agent12/issues/1">issue #1</a>.</p>
  <div class="tablewrap">
  <table>
    <thead><tr>
      <th>Model</th>
      <th>Easy (12)</th><th>time</th>
      <th>Hard (8)</th><th>time</th>
      <th>tok/s</th>
      <th>Hardware</th>
    </tr></thead>
    <tbody>
{{LOCAL_ROWS}}
    </tbody>
  </table>
  </div>

  <h2>Cloud reference (not competing — context)</h2>
  <div class="tablewrap">
  <table>
    <thead><tr>
      <th>Model</th>
      <th>Easy (12)</th><th>time</th>
      <th>Hard (8)</th><th>time</th>
      <th>tok/s</th>
      <th>Where it runs</th>
    </tr></thead>
    <tbody>
{{CLOUD_ROWS}}
    </tbody>
  </table>
  </div>

  <h2>Head-to-head model challenges (separate test — not comparable to the tables above)</h2>
  <p style="margin:0 0 .5rem 0;">When a new vision building model drops, it fights the same-size model it would replace in our daily setup: same prompts, seeds and token caps, each model on its own chat template and sampling settings, both converted to MLX the same way, graded by code only (unit tests, end states, exact answers). The newcomer needs a clear margin to take the slot. Scores are newcomer / rival.</p>
  <div class="tablewrap">
  <table>
    <thead><tr>
      <th>Date</th>
      <th>Newcomer vs rival</th>
      <th>Overall</th>
      <th>By category (newcomer / rival)</th>
      <th>Winner</th>
    </tr></thead>
    <tbody>
{{CHALLENGE_ROWS}}
    </tbody>
  </table>
  </div>

  <h2>Business race (separate test, not comparable to the tables above)</h2>
  <p style="margin:0 0 .5rem 0;">16 hard jobs from running a small shop: a 40-email inbox with scams in it, shipping runs, supplier reorders, invoices, price changes, photos of packing slips and invoices, and customer writing. Every tool is a mock. Tool and vision jobs are graded by code against the end state; writing jobs add a blind judge (Claude Opus 5.5, shuffled labels, 2 passes). Each model ran at its maker's top reasoning setting and the highest precision that fits 128 GB, MLX on one M5. One run per model, so gaps of a point or two are a tie. Round 1, method and limits: <a href="{{BUSINESS_DOC}}">suites/business</a>.</p>
  <div class="tablewrap">
  <table>
    <thead><tr>
      <th>#</th>
      <th>Model</th>
      <th>Final</th>
      <th>Code checks</th>
      <th>Jobs passed</th>
      <th>Writing (0-10)</th>
      <th>Time</th>
      <th>Peak memory</th>
    </tr></thead>
    <tbody>
{{BUSINESS_ROWS}}
    </tbody>
  </table>
  </div>

  <h2>Vendor-reported (NOT Agent-12 numbers — credited, not competing)</h2>
  <p style="margin:0 0 .5rem 0;">Models we have not run through Agent-12 yet. These scores are the vendor's own published numbers on the vendor's own benchmarks, linked to the source. They are not comparable to the tables above and move into the local table the day they get a real run.</p>
  <div class="tablewrap">
  <table>
    <thead><tr>
      <th>Model</th>
      <th>Their published scores</th>
      <th>Credit</th>
      <th>Agent-12 status</th>
    </tr></thead>
    <tbody>
{{REPORTED_ROWS}}
    </tbody>
  </table>
  </div>

  <div class="foot">
    <p><strong>How to trust a number here:</strong></p>
    <ul class="rules">
      <li>Every judge is smoke-tested on a known-good AND a known-bad
          reference solution before it judges anything real.</li>
      <li>Tasks that ship a test file pin its hash — editing the test scores zero.</li>
      <li>All rows run the same tasks, same caps, same judges, on the stated hardware.</li>
      <li>Cloud rows are labeled reference points, not contestants.</li>
    </ul>
    <p style="margin-top:1rem;">Tasks, judges, runner, and the validation gate are open:
    <a href="https://github.com/nicedreamzapp/agent12">github.com/nicedreamzapp/agent12</a>
    · <a href="https://github.com/nicedreamzapp/agent12/blob/main/METHODOLOGY.md">methodology</a>
    · <a href="https://github.com/nicedreamzapp/agent12/blob/main/CONTAMINATION.md">contamination policy</a>.
    Cloud reference times include network/API round-trips — that is the honest
    end-to-end experience. Updated {{UPDATED}}.</p>
    <p style="margin-top:1rem;"><b>Not sure what to run?</b>
    <a href="pick/">Tell it your Mac and what you want to do</a> and it names one model,
    with the memory and the measured result behind it.</p>
    <p style="margin-top:1rem;">This board is the agent coding suites. Everything else we
    log, including vision, speech, long context, tool calls and the community's own runs,
    is on <a href="all/">every test we log</a>. <a href="submit/">Adding a result</a>
    takes a form and no git, and the small tests are the point.</p>
    <p style="margin-top:1rem;">Wondering whether a model even fits your machine before you
    care how fast it is? <a href="mac-fit/">Will it fit my Mac</a> works the unified memory
    out per model from its own file list and config, Mac by Mac from 8 GB to 128 GB.</p>
    <p style="margin-top:1rem;">Launching an open model? <a href="day-one/">Day one builds</a> shows how we get
    tested Mac (MLX) and Windows (GGUF) builds posted the day the weights go public.</p>
    <p style="margin-top:1rem;">Want to actually run the winner? Every row here plugs straight into
    <a href="https://github.com/nicedreamzapp/claude-code-local">Claude Code Local</a>
    — Claude Code, 100% on-device on Apple Silicon, no cloud. Ready-made MLX builds on
    <a href="https://huggingface.co/divinetribe">Hugging Face</a>.</p>
  </div>
</main>
</body>
</html>
"""

if __name__ == "__main__":
    build()
