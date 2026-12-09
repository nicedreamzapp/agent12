"""Blind judge for the writing ("taste") jobs.

usage: judge.py --runs NAME1 NAME2 NAME3 [--suite biz2] [--passes 2] [--dry-run] [--judge-cmd "claude -p --model opus"]

For each taste job: the models' answers are shuffled and labeled A/B/C (a fresh shuffle per pass, so position bias
averages out), model names are scrubbed from the text, and the judge scores each answer 0-10 against the written rubric.
The judge is any command that reads the prompt on stdin and prints a reply containing the JSON verdict: --judge-cmd, or
$JUDGE_CMD, default "claude -p --model opus". The published results used Claude Opus 5.5 through the claude CLI. The label->model map is written to judge/label_map.json, which is never
put in any prompt. Output: judge/judge_results.json and judge/leaderboard.json.

Final job score for a taste job = (1 - w) x code-check score + w x judge score / 10, with w = 0.5 in round 1 and
suite_biz2.JUDGE_WEIGHT (0.7) in round 2. Every other job keeps its code score.
"""
from __future__ import annotations

import argparse
import json
import random
import os
import re
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import suite_biz as suite  # noqa: E402,F401  (round 1 default; --suite biz2 reads tasks2/ and writes judge2/)

JUDGE_CMD = os.environ.get("JUDGE_CMD", "claude -p --model opus")
JDIR = HERE / "judge"
NAME_WORDS = r"daisy\s*rose|radixark|qwen\s*\d*(\.\d+)?|inkling(\s*2)?(\s*mini)?|thinking\s*machines|alibaba|as an ai( language)? model"


def load_run(name):
    raw = HERE / "runs" / name / "raw.jsonl"
    rows = {}
    for l in raw.read_text().splitlines():
        if l.strip():
            r = json.loads(l)
            rows[r["id"]] = r
    return rows


def scrub(text, names):
    t = re.sub(NAME_WORDS, "[model]", text or "", flags=re.I)
    for n in names:
        t = re.sub(re.escape(n), "[model]", t, flags=re.I)
    return t


def prompt_for(task, labeled):
    parts = ["You are a strict, fair judge scoring writing for a small vape hardware shop (Divine Tribe, ineedhemp.com).",
             "Score each answer independently from 0 to 10 using the rubric. The answers are anonymous; judge only the text.",
             "Hard rules were already checked by code; still deduct if an answer breaks the task's rules.",
             "", "TASK GIVEN TO THE WRITER:", task["prompt"], "", "RUBRIC:", task["rubric"], ""]
    for lab, ans in labeled:
        parts += ["===== ANSWER %s =====" % lab, ans if ans.strip() else "(empty answer)", ""]
    parts += ['Reply with ONLY a JSON object, no other text: {"A": {"score": <0-10>, "why": "<one sentence>"}, "B": {...}, "C": {...}} '
              "with one key per answer label shown above."]
    return "\n".join(parts)


def ask_judge(prompt):
    with tempfile.TemporaryDirectory() as td:  # empty cwd: no project files for the judge to read
        r = subprocess.run(shlex.split(JUDGE_CMD), input=prompt, capture_output=True, text=True, timeout=900, cwd=td)
    out = r.stdout
    m = re.search(r"\{.*\}", out, re.S)
    if not m:
        raise RuntimeError("judge gave no JSON: %r" % out[-400:])
    return json.loads(m.group(0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", nargs="+", required=True)
    ap.add_argument("--passes", type=int, default=2)
    ap.add_argument("--dry-run", action="store_true", help="write the prompts, don't call the judge")
    ap.add_argument("--seed", type=int, default=1208)
    ap.add_argument("--suite", default="biz", choices=["biz", "biz2"], help="biz = round 1 (judge/), biz2 = round 2 (judge2/, tasks2/)")
    ap.add_argument("--judge-cmd", default=None, help='judge command, prompt on stdin (default $JUDGE_CMD or "claude -p --model opus")')
    a = ap.parse_args()
    global JDIR, JUDGE_CMD
    JUDGE_CMD = a.judge_cmd or JUDGE_CMD
    tdir, wj = HERE / "tasks", 0.5
    if a.suite == "biz2":
        import suite_biz2
        JDIR, tdir, wj = HERE / "judge2", HERE / "tasks2", suite_biz2.JUDGE_WEIGHT
    JDIR.mkdir(exist_ok=True)
    runs = {n: load_run(n) for n in a.runs}
    tasks = {t["id"]: t for t in json.loads((tdir / "tasks.json").read_text())}
    taste = [k for k, t in tasks.items() if t["cat"] == "taste"]
    rnd = random.Random(a.seed)
    label_map, scores = {}, {}
    for tid in taste:
        for p in range(a.passes):
            order = list(a.runs)
            rnd.shuffle(order)
            labs = [chr(65 + i) for i in range(len(order))]
            key = "%s#%d" % (tid, p)
            label_map[key] = dict(zip(labs, order))
            labeled = [(lab, scrub(runs[n].get(tid, {}).get("answer", ""), a.runs)) for lab, n in zip(labs, order)]
            pr = prompt_for(tasks[tid], labeled)
            (JDIR / ("prompt_%s_%d.txt" % (tid, p))).write_text(pr)
            if a.dry_run:
                continue
            res = ask_judge(pr)
            (JDIR / ("verdict_%s_%d.json" % (tid, p))).write_text(json.dumps(res, indent=1))
            for lab, n in zip(labs, order):
                v = res.get(lab, {})
                scores.setdefault(tid, {}).setdefault(n, []).append({"score": float(v.get("score", 0)), "why": v.get("why", "")})
            print("judged %s pass %d" % (tid, p + 1), flush=True)
    (JDIR / "label_map.json").write_text(json.dumps(label_map, indent=1))
    if a.dry_run:
        print("dry run: wrote %d prompts to %s (label map kept separately in label_map.json)" % (len(taste) * a.passes, JDIR))
        return
    board = {}
    for n in a.runs:
        jobs = {}
        for tid, r in runs[n].items():
            code = r["score"]
            if tid in scores:
                j = sum(x["score"] for x in scores[tid][n]) / len(scores[tid][n])
                jobs[tid] = {"code": code, "judge": round(j, 2), "final": round((1 - wj) * code + wj * j / 10, 4),
                             "why": [x["why"] for x in scores[tid][n]]}
            else:
                jobs[tid] = {"code": code, "final": code}
        tot = len(tasks)
        board[n] = {"final_pct": round(100 * sum(v["final"] for v in jobs.values()) / tot, 2),
                    "taste_judge_avg": round(sum(jobs[t]["judge"] for t in taste if t in jobs and "judge" in jobs[t]) / len(taste), 2),
                    "jobs": jobs}
    (JDIR / "judge_results.json").write_text(json.dumps({"suite": a.suite, "judge_weight": wj, "passes": a.passes, "scores": scores}, indent=1))
    (JDIR / "leaderboard.json").write_text(json.dumps(board, indent=1))
    for n, b in sorted(board.items(), key=lambda kv: -kv[1]["final_pct"]):
        print("%-28s final %.1f%%  taste judge avg %.1f/10" % (n, b["final_pct"], b["taste_judge_avg"]))


if __name__ == "__main__":
    main()
