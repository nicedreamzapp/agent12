#!/usr/bin/env python3
"""Builds docs/day-one/index.html: our day one Mac (MLX) and Windows (GGUF) builds, with live Hugging Face
numbers and live upstream PR status. Re-run any time to refresh:  python3 tools/day_one_page.py"""
import html, json, os, subprocess, urllib.request
from datetime import datetime, timezone

HF_USER = "divinetribe"
PRS = ["https://github.com/ml-explore/mlx-lm/pull/1710",
       "https://github.com/Neywa-Labs/mlx-vlm/pull/2856",
       "https://github.com/ml-explore/mlx-lm/pull/2128"]
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "docs", "day-one", "index.html")
HIDE = ("ablit", "heretic", "uncensor", "obliterat")


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": "agent12-day-one/1.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def pr(url):
    r = subprocess.run(["gh", "pr", "view", url, "--json", "title,state,mergedAt"], capture_output=True, text=True)
    d = json.loads(r.stdout)
    state = "merged %s" % d["mergedAt"][:10] if d.get("mergedAt") else d["state"].lower()
    repo = url.split("github.com/")[1].split("/pull/")[0]
    return repo, url.rsplit("/", 1)[1], d["title"], state


def main():
    models = get("https://huggingface.co/api/models?author=%s&limit=500&expand[]=downloads&expand[]=createdAt"
                 % HF_USER)
    total = sum(m.get("downloads", 0) for m in models)
    std = sorted((m for m in models if not any(h in m["id"].lower() for h in HIDE)),
                 key=lambda m: -m.get("downloads", 0))[:10]
    rows = "\n".join(
        '      <tr><td class="model"><a href="https://huggingface.co/%s">%s</a></td><td class="score">%s</td>'
        '<td class="secs">%s</td></tr>' % (m["id"], html.escape(m["id"].split("/")[1]),
                                          "{:,}".format(m.get("downloads", 0)), m.get("createdAt", "")[:10])
        for m in std)
    prs = "\n".join('      <tr><td class="model"><a href="%s">%s #%s</a></td><td class="hw">%s</td><td class="secs">%s</td></tr>'
                    % (u, r, n, html.escape(t), s) for u, (r, n, t, s) in ((u, pr(u)) for u in PRS))
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    page = TEMPLATE.format(n=len(models), total="{:,}".format(total), rows=rows, prs=prs, today=today, user=HF_USER)
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    open(OUT, "w").write(page)
    print("wrote", os.path.normpath(OUT), "|", len(models), "models,", total, "downloads in 30 days")


TEMPLATE = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Day one builds: Mac (MLX) and Windows (GGUF) on launch day | Agent-12</title>
<meta name="description" content="Tested Mac (MLX) and Windows (GGUF) builds of new open models, posted the day the weights go public.">
<style>
  :root {{ --bg:#f7f6f3; --panel:#fff; --ink:#1a1e24; --sub:#5b6472; --line:#e3e1db; --gold:#0b7a3e; --accent:#b4530a; }}
  @media (prefers-color-scheme: dark) {{ :root {{ --bg:#12151a; --panel:#1a1f27; --ink:#e8e6e1; --sub:#97a0ad;
    --line:#2a313b; --gold:#4cc47e; --accent:#e88a3a; }} }}
  * {{ box-sizing:border-box; margin:0; }}
  body {{ background:var(--bg); color:var(--ink); font:16px/1.55 -apple-system,"Segoe UI",Roboto,sans-serif; padding:2.5rem 1rem 4rem; }}
  main {{ max-width:980px; margin:0 auto; }}
  h1 {{ font-size:1.9rem; letter-spacing:-0.02em; }}
  .tag {{ color:var(--sub); margin:.4rem 0 1.6rem; max-width:46rem; }}
  h2 {{ font-size:1.05rem; margin:2.2rem 0 .6rem; color:var(--sub); text-transform:uppercase; letter-spacing:.08em; font-weight:600; }}
  .stats {{ display:flex; gap:1rem; flex-wrap:wrap; }}
  .stat {{ background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:.9rem 1.2rem; flex:1 1 200px; }}
  .stat b {{ display:block; font-size:1.6rem; color:var(--gold); font-variant-numeric:tabular-nums; }}
  .stat span {{ color:var(--sub); font-size:.9rem; }}
  .tablewrap {{ overflow-x:auto; background:var(--panel); border:1px solid var(--line); border-radius:10px; }}
  table {{ border-collapse:collapse; width:100%; }}
  th, td {{ padding:.65rem .9rem; text-align:left; border-top:1px solid var(--line); }}
  thead th {{ border-top:none; color:var(--sub); font-size:.78rem; text-transform:uppercase; letter-spacing:.06em; }}
  td.model {{ font-weight:600; }} td.score {{ font-weight:700; font-variant-numeric:tabular-nums; }}
  td.secs, td.hw {{ color:var(--sub); font-size:.9rem; }}
  a {{ color:var(--accent); }} td.model a {{ color:var(--ink); }}
  .steps {{ background:var(--panel); border:1px solid var(--line); border-radius:10px; padding:1rem 1.2rem 1rem 2.4rem; }}
  .steps li {{ margin:.35rem 0; }}
  .foot {{ margin-top:2.2rem; color:var(--sub); font-size:.9rem; max-width:46rem; }}
</style>
</head>
<body>
<main>
  <h1>Day one builds</h1>
  <p class="tag">When an open model drops, we convert it for Mac (MLX) and Windows (GGUF), run a real test on
  Apple Silicon, and post it to Hugging Face as soon as the weights are public, so Mac and PC users have
  tested builds from the start.</p>

  <div class="stats">
    <div class="stat"><b>{n}</b><span>models on Hugging Face</span></div>
    <div class="stat"><b>{total}</b><span>downloads in the last 30 days</span></div>
    <div class="stat"><b>2 merged</b><span>architecture ports in Apple's MLX tools</span></div>
  </div>

  <h2>How a launch day goes</h2>
  <ol class="steps">
    <li>We watch 25 open model labs and the Hugging Face trending list every 5 minutes.</li>
    <li>We also watch the open source model tools for new model designs, so we know a release is coming before the weights are public.</li>
    <li>When the weights land, the build machine converts them to MLX (4, 6 and 8 bit) and GGUF, with the vision tower kept.</li>
    <li>Every build answers a math question and describes a test image on a real Mac before it is posted. Builds that fail are not posted.</li>
    <li>If MLX can't run a new design yet, we write the support and send it upstream.</li>
  </ol>

  <h2>Most downloaded builds</h2>
  <div class="tablewrap"><table>
    <thead><tr><th>Build</th><th>Downloads (30 days)</th><th>Posted</th></tr></thead>
    <tbody>
{rows}
    </tbody>
  </table></div>

  <h2>Upstream work</h2>
  <div class="tablewrap"><table>
    <thead><tr><th>Pull request</th><th>What it does</th><th>Status</th></tr></thead>
    <tbody>
{prs}
    </tbody>
  </table></div>

  <div class="foot">
    <p><b>Launching an open model?</b> If you share weights or configs with launch partners ahead of time, we'd
    be glad to have tested Mac and Windows builds ready the hour you go public. Reach Matt Macosko at
    <a href="mailto:info@nicedreamzwholesale.com">info@nicedreamzwholesale.com</a> or on Hugging Face at
    <a href="https://huggingface.co/{user}">huggingface.co/{user}</a>.</p>
    <p style="margin-top:1rem;"><a href="../">Back to the Agent-12 leaderboard</a>. Numbers pulled live from
    Hugging Face and GitHub on {today}.</p>
  </div>
</main>
</body>
</html>
"""

if __name__ == "__main__":
    main()
