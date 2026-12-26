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
            "version": d.get("harness_version", "pre-1.0"),
            "date": (d.get("started_utc") or "")[:10]}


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
        ran = (easy or hard or {}).get("date", "")
        tr = (f'<tr><td class="model">{html.escape(row["display"])}'
              f'<span class="params">{html.escape(row.get("params", ""))}</span></td>'
              + f'<td class="secs">{ran or "—"}</td>'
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
    br = meta.get("business_race", {})
    business_rows = race_rows(br, "judge2")
    xr = meta.get("xmas_race", {})
    xmas_rows = race_rows(xr, xr.get("judge", "judge_xmas"), notes=xr.get("notes", {}))
    videos = json.loads((SITE / "videos.json").read_text())["videos"] if (SITE / "videos.json").exists() else []
    page = TEMPLATE.replace("{{REPORTED_ROWS}}", "\n".join(reported_rows))
    page = page.replace("{{BUSINESS_ROWS}}", "\n".join(business_rows) or '<tr><td colspan="8">No business race results yet.</td></tr>')
    page = page.replace("{{BUSINESS_DOC}}", html.escape(br.get("doc", "")))
    page = page.replace("{{XMAS_ROWS}}", "\n".join(xmas_rows) or '<tr><td colspan="8">No results yet.</td></tr>')
    page = page.replace("{{CURRENT_PICK}}", current_pick(meta.get("current_pick")))
    page = page.replace("{{VIDEO_WALL}}", video_wall(videos, thumb_prefix=""))
    page = page.replace("{{CHALLENGE_ROWS}}", "\n".join(challenge_rows) or '<tr><td colspan="5">No head-to-heads yet.</td></tr>')
    page = page.replace("{{LOCAL_ROWS}}", "\n".join(local_rows))
    page = page.replace("{{CLOUD_ROWS}}", "\n".join(cloud_rows))
    page = page.replace("{{UPDATED}}", meta.get("updated", ""))
    (OUT / "index.html").write_text(page)
    (OUT / "videos").mkdir(exist_ok=True)
    (OUT / "videos" / "index.html").write_text(
        VIDEOS_PAGE.replace("{{VIDEO_WALL}}", video_wall(videos, thumb_prefix="../")))
    print(f"wrote {OUT / 'index.html'} ({len(local_rows)} local rows, {len(cloud_rows)} cloud, "
          f"{len(xmas_rows)} 12/25 rows, {len(videos)} videos)")
    return videos


def race_rows(race, judge_dir, notes=None):
    """One table row per run in race["rows"], ranked by the blind-judge final score in judge_dir."""
    out = []
    lb_path = BUSINESS / judge_dir / "leaderboard.json"
    if not race or not lb_path.exists():
        return out
    lb = json.loads(lb_path.read_text())
    ranked = sorted((n for n in race["rows"] if n in lb), key=lambda n: -lb[n]["final_pct"])
    for i, name in enumerate(ranked, 1):
        res = json.loads((BUSINESS / "runs" / name / "results.json").read_text())
        peak = max([j.get("peak_gb") or 0 for j in res.get("jobs", [])] or [0])
        note = (notes or {}).get(name)
        out.append(
            f'<tr><td>{i}</td><td class="model">{html.escape(race["rows"][name])}'
            + (f'<span class="params">{html.escape(note)}</span>' if note else "") + '</td>'
            f'<td class="score{" gold" if i == 1 else ""}">{lb[name]["final_pct"]:.1f}</td>'
            f'<td class="secs">{res["score_pct"]:.1f}%</td>'
            f'<td class="secs">{res["passed"]}/{res["jobs_total"]}</td>'
            f'<td class="secs">{lb[name]["taste_judge_avg"]:.1f}</td>'
            f'<td class="secs">{res["total_secs"] / 60:.1f} min</td>'
            f'<td class="secs">{peak:.1f} GB</td></tr>')
    return out


def current_pick(cp):
    if not cp:
        return ""
    stats = "".join(f'<div class="pk-stat"><b>{html.escape(n)}</b><span>{html.escape(l)}</span></div>'
                    for n, l in cp.get("stats", []))
    return (f'<section class="pick"><div class="pk-main"><div class="pk-eyebrow">Current pick · since {html.escape(cp.get("since", ""))}</div>'
            f'<div class="pk-name">{html.escape(cp["name"])}</div><p>{html.escape(cp.get("line", ""))}</p></div>'
            f'<div class="pk-stats">{stats}</div></section>')


def _fmt_date(d):
    import datetime
    try:
        return datetime.date.fromisoformat(d).strftime("%b %-d, %Y")
    except ValueError:
        return d


def video_wall(videos, thumb_prefix="", wrap_class="vw"):
    """Lazy grid of race videos: a thumbnail button per video, the player only loads on click."""
    tiles = []
    for n, v in enumerate(videos):
        vid = v["id"]
        soon = vid == "NEW_YOUTUBE_ID"
        thumb = (thumb_prefix + v["thumb"]) if v.get("thumb") else f"https://i.ytimg.com/vi/{vid}/hqdefault.jpg"
        chips = "".join(f'<span class="vw-chip">{html.escape(m)}</span>' for m in v.get("models", []))
        badge = '<span class="vw-new">New · coming to YouTube</span>' if soon else ""
        link = "" if soon else f' · <a href="https://youtu.be/{vid}" target="_blank" rel="noopener">YouTube</a>'
        if v.get("article"):
            link += f' · <a href="{html.escape(v["article"])}" target="_blank" rel="noopener">Write-up</a>'
        tiles.append(
            f'<article class="vw-tile{" vw-feat" if n == 0 else ""}"><button class="vw-play" type="button" data-yt="{html.escape(vid)}" '
            f'aria-label="Play: {html.escape(v["title"])}"><img src="{html.escape(thumb)}" alt="{html.escape(v["title"])}" '
            f'loading="lazy" decoding="async" width="480" height="270"><span class="vw-btn" aria-hidden="true">&#9654;</span>'
            f'<span class="vw-dur">{html.escape(v.get("dur", ""))}</span>{badge}</button>'
            f'<div class="vw-body"><div class="vw-meta">{_fmt_date(v["date"])}{link}</div>'
            f'<h3>{html.escape(v["title"])}</h3><div class="vw-chips">{chips}</div>'
            f'<p>{html.escape(v.get("result", ""))}</p>'
            + (f'<div class="vw-detail">{html.escape(v["detail"])}</div>' if v.get("detail") else "")
            + '</div></article>')
    return (WALL_CSS + f'<div class="{wrap_class}">' + "".join(tiles) + '</div>' + WALL_JS)


WALL_CSS = """<style>
.vw { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 14px; margin: 0 0 8px; }
.vw-tile.vw-feat { grid-column: 1 / -1; flex-direction: row; }
.vw-feat .vw-play { flex: 0 0 56%; width: 56%; }
.vw-feat .vw-body { padding: 16px 20px; justify-content: center; gap: 9px; }
.vw-feat .vw-body h3 { font-size: 1.3rem; }
.vw-feat .vw-body p { font-size: 1rem; }
.vw-feat .vw-detail { font-weight: 600; font-size: .9rem; color: var(--fg, #f7f7f7); opacity: .85; }
.vw-tile { display: flex; flex-direction: column; background: var(--bg-card, #1a1a1a); border: 1px solid var(--border, rgba(212,175,55,0.2));
  border-radius: 12px; overflow: hidden; }
.vw-play { position: relative; display: block; width: 100%; aspect-ratio: 16 / 9; padding: 0; margin: 0; border: 0;
  background: #000; cursor: pointer; overflow: hidden; }
.vw-play img { width: 100%; height: 100%; object-fit: cover; display: block; }
.vw-play iframe { position: absolute; inset: 0; width: 100%; height: 100%; border: 0; }
.vw-btn { position: absolute; left: 50%; top: 50%; transform: translate(-50%, -50%); width: 58px; height: 40px; border-radius: 10px;
  background: rgba(220,0,0,0.9); color: #fff; font-size: 1.1rem; display: grid; place-items: center; }
.vw-dur { position: absolute; right: 8px; bottom: 8px; background: rgba(0,0,0,0.78); color: #fff; font-size: .74rem; font-weight: 700;
  padding: 1px 6px; border-radius: 4px; }
.vw-new { position: absolute; left: 8px; top: 8px; background: var(--gold, #d4af37); color: #111; font-size: .72rem; font-weight: 800;
  padding: 2px 8px; border-radius: 999px; }
.vw-play.soon::after { content: "Coming soon to YouTube"; position: absolute; inset: 0; display: grid; place-items: center;
  background: rgba(0,0,0,0.72); color: #fff; font-weight: 800; }
.vw-body { padding: 10px 14px 13px; display: flex; flex-direction: column; gap: 6px; flex: 1; }
.vw-meta { font-size: .78rem; font-weight: 700; color: var(--muted, #909090); }
.vw-meta a { color: var(--gold, #d4af37); text-decoration: none; }
.vw-body h3 { font-size: .98rem; line-height: 1.3; margin: 0; color: var(--fg, #fff); font-weight: 800; }
.vw-chips { display: flex; flex-wrap: wrap; gap: 4px; }
.vw-chip { font-size: .72rem; font-weight: 700; padding: 1px 8px; border-radius: 999px; color: var(--gold, #d4af37);
  background: rgba(212,175,55,0.08); border: 1px solid var(--border, rgba(212,175,55,0.2)); }
.vw-body p { margin: 0; font-size: .88rem; line-height: 1.45; font-weight: 600; color: var(--fg, #f7f7f7); }
@media (max-width: 860px) { .vw { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
@media (max-width: 640px) { .vw-tile.vw-feat { flex-direction: column; } .vw-feat .vw-play { width: 100%; flex: none; }
  .vw-feat .vw-body { padding: 10px 14px 13px; } .vw-feat .vw-body h3 { font-size: 1.05rem; } }
@media (max-width: 520px) { .vw { grid-template-columns: 1fr; gap: 12px; } }
</style>"""

WALL_JS = """<script>
(function () {
  document.querySelectorAll('.vw-play').forEach(function (b) {
    b.addEventListener('click', function () {
      var id = b.getAttribute('data-yt');
      if (!id || id === 'NEW_YOUTUBE_ID') { b.classList.add('soon'); return; }
      if (b.querySelector('iframe')) return;
      b.innerHTML = '<iframe src="https://www.youtube-nocookie.com/embed/' + id + '?autoplay=1&rel=0" title="' +
        (b.getAttribute('aria-label') || 'video') + '" allow="autoplay; encrypted-media; picture-in-picture; fullscreen" allowfullscreen></iframe>';
    });
  });
})();
</script>"""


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
  td.model { font-weight: 600; white-space: normal; min-width: 260px; max-width: 420px; }
  .params { display: block; font-weight: 400; font-size: .78rem; color: var(--sub); white-space: normal; }
  td.score { font-variant-numeric: tabular-nums; font-weight: 700; }
  td.score.gold { color: var(--gold); }
  td.secs { font-variant-numeric: tabular-nums; color: var(--sub); }
  td.hw { color: var(--sub); font-size: .85rem; white-space: normal; }
  td.na { color: var(--line); }
  .foot { margin-top: 2.2rem; color: var(--sub); font-size: .9rem; max-width: 46rem; }
  .foot a { color: var(--accent); }
  .rules { margin-top: 1rem; padding-left: 1.2rem; }
  .rules li { margin: .35rem 0; }
  .pick { display: flex; flex-wrap: wrap; gap: 1rem 1.4rem; align-items: center; background: var(--panel);
          border: 1px solid var(--line); border-left: 4px solid var(--gold); border-radius: 10px; padding: 1rem 1.2rem; }
  .pk-main { flex: 1 1 340px; }
  .pk-eyebrow { color: var(--gold); font-size: .74rem; font-weight: 700; text-transform: uppercase; letter-spacing: .08em; }
  .pk-name { font-size: 1.15rem; font-weight: 700; margin: .15rem 0 .25rem; }
  .pk-main p { color: var(--sub); font-size: .92rem; }
  .pk-stats { flex: 1 1 380px; display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: .5rem; }
  .pk-stat { border: 1px solid var(--line); border-radius: 8px; padding: .45rem .6rem; }
  .pk-stat b { display: block; font-size: 1.15rem; font-variant-numeric: tabular-nums; }
  .pk-stat span { display: block; font-size: .74rem; color: var(--sub); line-height: 1.3; }
  @media (max-width: 560px) { .pk-stats { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  .vw { --bg-card: var(--panel); --border: var(--line); --fg: var(--ink); --muted: var(--sub); --gold: var(--accent); }
</style>
</head>
<body>
<main>
  <h1>Agent-12 <span style="color:var(--sub); font-weight:400;">— the local agent leaderboard</span></h1>
  <p class="tag">Which model can actually be your agent on your own hardware?
  Measured by doing real agent tasks in a sandboxed working directory —
  judged by the filesystem, never by the model's prose. Temperature 0, fixed
  caps, fresh sandbox per task, one variable moved per comparison.</p>

{{CURRENT_PICK}}

  <h2 id="videos">Watch the races</h2>
  <p class="tag" style="margin-bottom:.8rem;">Every public race and model test video, newest first. Tap a thumbnail to play it here. <a href="videos/" style="color:var(--accent);">Video page</a></p>
{{VIDEO_WALL}}

  <h2>Christmas race, 2026-12-25 (business suite, round 2)</h2>
  <p style="margin:0 0 .5rem 0;">Two new models tried to take the current pick's job: Agent-Venus 35B-A3B (a Qwen4 fine-tune built for multi-step tool work) and Muse Glimmer 1.5 30B. Same 16 hard jobs as the 12/8 round 2, same mock shop, same top reasoning setting, run on the same M5. The writing jobs of all four runs were judged blind together, so the Qwen4 numbers move a few tenths from the 12/8 table. One run per model, so gaps of a point or two are a tie; these gaps are not.</p>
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
{{XMAS_ROWS}}
    </tbody>
  </table>
  </div>

  <h2>Local models, agent coding suites (history, run Aug to Sep 2026)</h2>
  <p class="tag">Measured in Agent-12's own reference harness (Anvil, a ~550-token native
  terminal engine with per-model tool-call dialects) — <b>not inside Claude Code</b>. The same
  model inside Claude Code as installed scores and times differently, because that harness
  sends far more tool tokens per turn; the harness is held fixed here so models can be
  compared with each other. See <a href="https://github.com/nicedreamzapp/agent12/blob/main/METHODOLOGY.md">METHODOLOGY</a>
  and the measured gap in <a href="https://github.com/nicedreamzapp/agent12/issues/1">issue #1</a>.
  These rows are kept as history with their run dates. Qwen4 35B-A3B has not been through these
  two suites yet; its results are the business races above and below.</p>
  <div class="tablewrap">
  <table>
    <thead><tr>
      <th>Model</th>
      <th>Run</th>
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
      <th>Run</th>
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

  <h2>Business race, 2026-12-08 (separate test, not comparable to the coding tables)</h2>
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

VIDEOS_PAGE = (TEMPLATE.split("<body>")[0].replace(
    "<title>Agent-12 — the local agent leaderboard</title>",
    "<title>Agent-12 · race videos</title>") + """<body>
<main>
  <h1>Agent-12 <span style="color:var(--sub); font-weight:400;">· race videos</span></h1>
  <p class="tag">Every public local model race and test we have filmed, newest first. Tap a thumbnail
  to play it here. Scores and method for each race are on <a href="../" style="color:var(--accent);">the board</a>.</p>
{{VIDEO_WALL}}
</main>
</body>
</html>
""")

SNIPPET_HEAD = """<!-- Race video wall: every public local model race/test video, newest first.
     Built by agent12/build_site.py --wall-snippet from site/videos.json. Not live anywhere.
     Drop inside <div class="dt-sw"> on /software/local-ai-models/; it uses that page's
     --bg-card / --border / --gold / --fg / --muted colors and falls back to the same values on its own.
     Thumbnails load from i.ytimg.com only as they scroll into view; players load only on click. -->
<section id="race-videos">
  <div class="section-eyebrow">Watch the races</div>
  <h2 class="section-title">Every local AI model race we have filmed, on one Mac</h2>
"""

if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--wall-snippet", help="also write the video wall as a standalone HTML snippet here")
    ap.add_argument("--wall-thumb-prefix", default="", help="prefix for local thumbnails in the snippet")
    a = ap.parse_args()
    vids = build()
    if a.wall_snippet:
        Path(a.wall_snippet).write_text(SNIPPET_HEAD + video_wall(vids, thumb_prefix=a.wall_thumb_prefix) + "\n</section>\n")
        print(f"wrote {a.wall_snippet}")
