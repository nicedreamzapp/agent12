"""Run ONE model through the business-day suite: round 1 (20 jobs, --suite biz) or round 2 (16 jobs, --suite biz2).

usage:
  race.py --model-path PATH --name NAME --reasoning-effort xhigh [--suite biz2]   # real run
  race.py --stub --name stub-smoke [--suite biz2]                                 # plumbing test: a stub "model" replays the scripted solutions
  options: --only id1,id2   --max-turns 30   --max-job-tokens 24000

Fairness: identical tasks/prompts/seeds for every model; the same max_tokens and tool_turn_tokens caps (CLI flags); the model's OWN chat template (tools passed the standard tools= way); sampling from the model's OWN
generation_config.json; template_kwargs (reasoning_effort) only when the template knows the switch; tool calls parsed
by mlx-vlm's own parser for that template (falls back to the generic <tool_call> parser). Loop guards that apply to
every model equally: a turn cap per job (min(job's max_rounds, --max-turns)), an output-token cap per job, and a stop
when the exact same tool calls repeat 4 rounds in a row (no mock tool is flaky, so that is always a loop).

Resumable: jobs already in runs/NAME/raw.jsonl are skipped. results.json is rebuilt after every job.
Worker python: the model runs in a child process using --python / $RACE_PYTHON (default: this interpreter), so the
harness can live in a plain venv while mlx-vlm lives in another.

Optional machine hooks (all no-ops unless set): $RACE_BIGJOB_CMD is run as `CMD start` before and `CMD end` after a
real run (on my Mac it pauses other GPU jobs); $RACE_MEM_CLIENT_DIR is a folder holding a mem_client.py with
reserve(name, gb, timeout=, ttl=) used to reserve unified memory. --no-bigjob skips both.
"""
from __future__ import annotations

import argparse
import contextlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import suite_biz as suite  # noqa: E402  (round 1, the default; --suite biz2 swaps in suite_biz2 via use_suite)

CFG = json.loads((HERE / "config.json").read_text()) if (HERE / "config.json").exists() else {}  # optional
PY = os.environ.get("RACE_PYTHON") or sys.executable
HF_HUB = Path(os.environ.get("HF_HUB_CACHE") or Path(os.environ.get("HF_HOME") or Path.home() / ".cache/huggingface") / "hub")
RUNS = HERE / "runs"
TASK_DIR = HERE / "tasks"
SUITE, SELFTEST = "biz", "selftest_biz"
STUB_CHUNK = 1  # stub replays this many recorded tool calls per round (round 1 keeps 1)


def use_suite(name):
    """--suite biz (round 1, default, unchanged) or biz2 (round 2: suite_biz2, tasks2/, runs named *-r2 by convention)."""
    global suite, TASK_DIR, SUITE, SELFTEST, STUB_CHUNK
    import importlib
    if name == "biz2":
        suite, TASK_DIR, SUITE, SELFTEST, STUB_CHUNK = importlib.import_module("suite_biz2"), HERE / "tasks2", "biz2", "selftest_biz2", 3
LOOP_REPEATS = 4


def log(msg, run_dir=None):
    line = "%s %s" % (time.strftime("%H:%M:%S"), msg)
    print(line, flush=True)
    if run_dir:
        with open(run_dir / "race.log", "a") as f:
            f.write(line + "\n")


def tasks_load():
    """Build once into tasks/ (or tasks2/) so every model gets byte-identical inputs."""
    p = TASK_DIR / "tasks.json"
    if not p.exists():
        TASK_DIR.mkdir(exist_ok=True)
        tasks = suite.build(TASK_DIR)
        for t in tasks:  # store image paths relative to the repo so tasks.json is portable
            if t.get("image") and Path(t["image"]).resolve().is_relative_to(HERE):
                t["image"] = str(Path(t["image"]).resolve().relative_to(HERE))
        p.write_text(json.dumps(tasks, indent=1))
    tasks = json.loads(p.read_text())
    for t in tasks:
        if t.get("image") and not Path(t["image"]).is_absolute():
            t["image"] = str(HERE / t["image"])
    return tasks


# ------------------------------------------------------------------ text helpers
def sampling_from(gen_cfg_path):
    g = json.loads(Path(gen_cfg_path).read_text()) if gen_cfg_path and Path(gen_cfg_path).exists() else {}
    s = {}
    if g.get("do_sample") is False:
        s["temperature"] = 0.0
    else:
        s["temperature"] = float(g.get("temperature", 1.0))
        for k, cast in (("top_p", float), ("top_k", int), ("min_p", float)):
            if k in g:
                s[k] = cast(g[k])
    if g.get("repetition_penalty") not in (None, 1.0):
        s["repetition_penalty"] = float(g["repetition_penalty"])
    if g.get("presence_penalty") not in (None, 0.0):
        s["presence_penalty"] = float(g["presence_penalty"])
    return s


INK_MSG = re.compile(r"<\|message[a-z_]*\|>(.*?)(?:<\|end_message\|>|$)", re.S)


def clean_answer(prompt, text):
    """Return (thinking, visible answer) for <think>-style and Inkling message-style outputs."""
    thinking = ""
    if "</think>" in text:
        thinking, text = text.rsplit("</think>", 1)
    elif prompt.rstrip().endswith("<think>"):
        return text, ""
    if "<|content_" in text:  # Inkling: keep only plain text messages (thinking kind is content_thinking)
        if not text.lstrip().startswith("<|message"):
            text = "<|message_model|>" + text
        keep = []
        for body in INK_MSG.findall(text):
            m = re.match(r"[^<]*<\|content_([a-z_]+)\|>(.*)", body, re.S)
            if not m:
                continue
            kind, b = m.group(1), m.group(2)
            if any(x in kind for x in ("think", "reason", "invoke", "tool")):
                thinking += b
            else:
                keep.append(b)
        text = "\n".join(keep)
    text = re.sub(r"<\|[^|>]{1,40}\|>", "", text)
    return thinking, text.strip()


def parse_generic(ans):
    """run_model.py's parser: Qwen XML <function=...> or JSON inside <tool_call>."""
    calls = []
    for blk in re.findall(r"<tool_call>(.*?)(?:</tool_call>|$)", ans, re.S):
        blk = blk.strip()
        m = re.search(r"<function=([^>\s]+)>(.*?)(?:</function>|$)", blk, re.S)
        if m:
            args = {}
            for k, v in re.findall(r"<parameter=([^>\s]+)>\s*(.*?)\s*</parameter>", m.group(2), re.S):
                try:
                    args[k] = json.loads(v)
                except Exception:
                    args[k] = v
            calls.append({"name": m.group(1), "arguments": args})
            continue
        try:
            j = json.loads(blk)
            a = j.get("arguments", j.get("parameters", {}))
            calls.append({"name": j["name"], "arguments": json.loads(a) if isinstance(a, str) else a})
        except Exception:
            pass
    return calls


# ------------------------------------------------------------------ runners
class MlxRunner:
    def __init__(self, model_dir, sampling, template_kwargs, max_tokens, tool_turn_tokens):
        import mlx.core as mx
        from mlx_vlm import load, generate
        self.mx, self._generate = mx, generate
        self.model, self.processor = load(model_dir)
        self.tok = getattr(self.processor, "tokenizer", self.processor)
        tmpl = getattr(self.processor, "chat_template", None) or getattr(self.tok, "chat_template", "") or ""
        tmpl = tmpl if isinstance(tmpl, str) else json.dumps(tmpl)
        self.tk = {k: v for k, v in (template_kwargs or {}).items() if k in tmpl}
        self.sampling, self.max_tokens, self.tool_turn_tokens = sampling, max_tokens, tool_turn_tokens
        self.tool_module, self.parser = None, "generic"
        try:
            from mlx_vlm.tools import _infer_tool_parser_from_processor, load_tool_module
            name = _infer_tool_parser_from_processor(self.processor)
            if name:
                self.tool_module, self.parser = load_tool_module(name), name
        except Exception as e:
            print("tool parser inference failed: %r (using generic)" % (e,), flush=True)

    def render(self, messages, tools=None):
        kw = dict(tokenize=False, add_generation_prompt=True, **self.tk)
        if tools:
            kw["tools"] = tools
        try:
            return self.processor.apply_chat_template(messages, **kw)
        except Exception:
            return self.tok.apply_chat_template(messages, **kw)

    def gen(self, prompt, seed, max_tokens, image=None):
        self.mx.random.seed(seed)
        t0 = time.time()
        r = self._generate(self.model, self.processor, prompt, image=image, max_tokens=max_tokens, seed=seed,
                           verbose=False, **self.sampling)
        return r.text, {"prompt_tokens": r.prompt_tokens, "gen_tokens": r.generation_tokens, "gen_tps": r.generation_tps,
                        "prompt_tps": r.prompt_tps, "peak_gb": r.peak_memory, "secs": round(time.time() - t0, 2),
                        "finish": getattr(r, "finish_reason", None)}

    def parse_calls(self, text):
        if self.tool_module is not None:
            try:
                from mlx_vlm.tools import process_tool_calls
                pr = process_tool_calls(text, self.tool_module, suite.TOOLS)
                calls = []
                for c in pr.calls:
                    a = c["function"]["arguments"]
                    calls.append({"name": c["function"]["name"], "arguments": json.loads(a) if isinstance(a, str) else a})
                if calls:
                    return calls
            except Exception:
                pass
        return parse_generic(text)


def qwen4_ref_dir(model_dir):
    """Folder holding Qwen's OWN processor/tokenizer configs. The MLX conversion rewrote processor_config.json and
    tokenizer_config.json to Qwen3VLProcessor, so fall back to the original Qwen HF snapshot (same code + tiktoken).
    Set $QWEN4_REF_DIR to point at that snapshot directly; otherwise the Hugging Face cache is searched."""
    import glob
    cands = [str(model_dir)] + ([os.environ["QWEN4_REF_DIR"]] if os.environ.get("QWEN4_REF_DIR") else []) + \
        sorted(glob.glob(str(HF_HUB / "models--Qwen--Qwen4-*/snapshots/*")))
    for c in cands:
        pc = Path(c, "processor_config.json")
        if pc.exists() and "Qwen4VLProcessor" in pc.read_text() and Path(c, "encoding_qwen4.py").exists():
            return c
    raise SystemExit("no folder with Qwen's own Qwen4VLProcessor config found (download the original Qwen4 repo, or set QWEN4_REF_DIR)")


def is_qwen4(model_dir):
    try:
        cfg = json.loads(Path(model_dir, "config.json").read_text())
    except Exception:
        return False
    return str(cfg.get("model_type", "")).startswith("qwen4") and Path(model_dir, "encoding_qwen4.py").exists()


class Q4Prompt(str):
    """The rendered prompt string (for logs/clean_answer) that also carries the messages and tools, so gen() can
    tokenize them the Qwen way (segment tokens, never re-tokenizing the flat string)."""


class Qwen4Runner:
    """Qwen4 has no Jinja template: prompts come from Qwen's own Qwen4ChatEncoder through its Qwen4VLProcessor
    (tools passed in, reasoning_effort, preserve_thinking on), images go through that processor, and replies are parsed
    from the generated token ids with Qwen's parse_assistant_response_ids. The MLX weights still run in mlx-vlm."""

    def __init__(self, model_dir, sampling, template_kwargs, max_tokens, tool_turn_tokens):
        import importlib
        import mlx.core as mx
        from mlx_vlm import load, generate
        from transformers.dynamic_module_utils import get_class_from_dynamic_module
        self.mx, self._generate = mx, generate
        self.model, self.mlx_processor = load(model_dir, trust_remote_code=True)
        ref = qwen4_ref_dir(model_dir)
        self.qproc = get_class_from_dynamic_module("processing_qwen4.Qwen4VLProcessor", ref).from_pretrained(ref, trust_remote_code=True)
        self.qtok = self.qproc.tokenizer
        enc_mod = importlib.import_module(type(self.qtok).__module__.rsplit(".", 1)[0] + ".encoding_qwen4")
        self.Encoder, self._parse_ids = enc_mod.Qwen4ChatEncoder, enc_mod.parse_assistant_response_ids
        effort = (template_kwargs or {}).get("reasoning_effort")
        if effort is not None and effort not in self.Encoder.SUPPORTED_REASONING_EFFORTS:
            raise SystemExit("Qwen4 reasoning_effort must be one of %s, got %r" % (self.Encoder.SUPPORTED_REASONING_EFFORTS, effort))
        self.tk = {"reasoning_effort": effort} if effort is not None else {}
        probe = self.qproc.apply_chat_template([{"role": "user", "content": "hi"}], add_generation_prompt=True, tokenize=False,
                                               preserve_thinking=True, **self.tk)
        want = "Reasoning effort is set to %s." % (effort or "high")
        if want not in probe:
            raise SystemExit("Qwen4 encoder did not apply %r" % want)
        self.think_o = self.qtok.tokenize_segment("<think>", allow_special=True)[0]
        eos = getattr(self.model.config, "eos_token_id", None) or []
        self.eos = set(eos if isinstance(eos, list) else [eos])
        self.sampling, self.max_tokens, self.tool_turn_tokens = sampling, max_tokens, tool_turn_tokens
        self.parser = "qwen4 parse_assistant_response_ids (Qwen4ChatEncoder, %s)" % Path(ref).name[:12]
        self.meta_extra = {"chat_encoder": "Qwen4ChatEncoder via Qwen4VLProcessor (%s)" % ref, "preserve_thinking": True,
                           "effort_line_in_prompt": want}
        self._last = None

    def render(self, messages, tools=None):
        s = Q4Prompt(self.qproc.apply_chat_template(messages, tools=tools or None, add_generation_prompt=True, tokenize=False,
                                                    preserve_thinking=True, **self.tk))
        s.msgs, s.tools = messages, tools or None
        return s

    def gen(self, prompt, seed, max_tokens, image=None):
        mx = self.mx
        msgs, imgs = json.loads(json.dumps(prompt.msgs)), list(image or [])
        for m in msgs:  # hand each image placeholder its file, in reading order, the way Qwen's processor collects them
            if isinstance(m.get("content"), list):
                for p in m["content"]:
                    if isinstance(p, dict) and p.get("type") == "image" and not any(k in p for k in ("image", "url", "path")) and imgs:
                        p["image"] = imgs.pop(0)
        enc = self.qproc.apply_chat_template(msgs, tools=prompt.tools, add_generation_prompt=True, tokenize=True,
                                             return_dict=True, return_tensors="np", preserve_thinking=True, **self.tk)
        kw = {"input_ids": mx.array(enc["input_ids"]), "mask": mx.array(enc["attention_mask"])}
        if "pixel_values" in enc:
            kw["pixel_values"] = mx.array(enc["pixel_values"])
            kw["image_grid_thw"] = mx.array(enc["image_grid_thw"])
        self.mx.random.seed(seed)
        t0 = time.time()
        r = self._generate(self.model, self.mlx_processor, "", max_tokens=max_tokens, seed=seed, verbose=False,
                           **kw, **self.sampling)
        ids = [int(t) for t in (r.token_ids or [])]
        while ids and ids[-1] in self.eos:
            ids.pop()
        text = "<think>" + self.qtok.decode(ids)  # raw model output, including the prefilled <think>
        try:
            p = self._parse_ids([self.think_o] + ids, self.qtok)
            calls = [{"name": c["name"], "arguments": c["arguments"]} for c in p["tool_calls"]]
            self._last = {"thinking": p["reasoning_content"] or "", "answer": (p["content"] or "").strip(), "calls": calls}
        except ValueError as e:  # unfinished think/tool block (ran out of tokens): no answer, no calls
            self._last = {"thinking": text, "answer": "", "calls": [], "parse_error": str(e)}
        return text, {"prompt_tokens": r.prompt_tokens, "gen_tokens": r.generation_tokens, "gen_tps": r.generation_tps,
                      "prompt_tps": r.prompt_tps, "peak_gb": r.peak_memory, "secs": round(time.time() - t0, 2),
                      "finish": getattr(r, "finish_reason", None)}

    def parsed(self, prompt, text):
        """(thinking, final answer) from Qwen's own parser for the reply gen() just produced."""
        return self._last["thinking"], self._last["answer"]

    def parse_calls(self, text):
        return self._last["calls"]

    def assistant_extra(self):
        """preserve_thinking: the turn's reasoning goes back into history, as Qwen documents."""
        return {"reasoning_content": self._last["thinking"]}


class StubRunner:
    """No model. Replays the scripted perfect solution as <tool_call> text, one call per round, so the real loop,
    parser, mock tools and graders all run end to end."""
    parser, tk, sampling = "generic(stub)", {}, {"stub": True}

    def __init__(self, max_tokens, tool_turn_tokens):
        import importlib
        S = importlib.import_module(SELFTEST)
        self.S, self.script, self.max_tokens, self.tool_turn_tokens = S, [], max_tokens, tool_turn_tokens

    def prepare(self, t):
        if t["cat"] == "tools":
            rec = []
            real = self.S.T
            self.S.T = lambda env, n, a: (rec.append({"name": n, "arguments": a}), real(env, n, a))[1]
            try:
                final = self.S.SOLVERS[t["id"]](suite.make_env(t))
            finally:
                self.S.T = real
            ch = [rec[i:i + STUB_CHUNK] for i in range(0, len(rec), STUB_CHUNK)]
            self.script = ['<think>stub</think>' + "".join('<tool_call>%s</tool_call>' % json.dumps(c) for c in g) for g in ch] + ["<think>stub</think>" + final]
        elif t["cat"] == "taste":
            self.script = ["<think>stub</think>" + self.S.TASTE_GOOD[t["id"]]]
        else:
            self.script = ["<think>stub</think>" + self.S.vision_good(t)]

    def render(self, messages, tools=None):
        return json.dumps(messages)[-200:]

    def gen(self, prompt, seed, max_tokens, image=None):
        text = self.script.pop(0) if self.script else "done"
        return text, {"prompt_tokens": len(prompt) // 4, "gen_tokens": len(text) // 4, "secs": 0.0, "finish": "stop"}

    def parse_calls(self, text):
        return parse_generic(text)


# ------------------------------------------------------------------ one job
def run_job(R, t, max_turns, max_job_tokens):
    if hasattr(R, "prepare"):
        R.prepare(t)
    if t["cat"] != "tools":
        if t["cat"] == "vision":
            msgs = [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": t["prompt"]}]}]
            prompt = R.render(msgs)
            text, st = R.gen(prompt, t["seed"], R.max_tokens, image=[t["image"]])
        else:
            prompt = R.render([{"role": "user", "content": t["prompt"]}])
            text, st = R.gen(prompt, t["seed"], R.max_tokens)
        thinking, ans = R.parsed(prompt, text) if hasattr(R, "parsed") else clean_answer(prompt, text)
        score, note = suite.grade(t, ans)
        stop = "length" if (not ans and st["gen_tokens"] >= R.max_tokens - 1) else "answered"
        return {"score": score, "note": note, "answer": ans, "thinking_chars": len(thinking), "raw": text,
                "calls": [st], "rounds": 1, "stop": stop}
    env = suite.make_env(t)
    msgs = [{"role": "system", "content": t["system"]}] + list(t.get("history", [])) + [{"role": "user", "content": t["prompt"]}]
    transcript, calls_st, final, stop, last, same = [], [], "", "turn_cap", None, 0
    turns = min(t.get("max_rounds", max_turns), max_turns)
    for rnd in range(turns):
        prompt = R.render(msgs, tools=suite.TOOLS)
        text, st = R.gen(prompt, t["seed"] + rnd, R.tool_turn_tokens)
        calls_st.append(st)
        thinking, ans = R.parsed(prompt, text) if hasattr(R, "parsed") else clean_answer(prompt, text)
        calls = R.parse_calls(text if "<|content_" in text else ans)
        transcript.append({"round": rnd, "raw": text, "calls": calls})
        if not calls:
            final, stop = ans, "answered"
            break
        sig = json.dumps(calls, sort_keys=True)
        same = same + 1 if sig == last else 1
        last = sig
        tcs = [{"id": "call_%d_%d" % (rnd, i), "type": "function", "function": {"name": c["name"], "arguments": c["arguments"]}}
               for i, c in enumerate(calls)]
        content = ans.split("<tool_call>")[0].strip()
        msgs.append({"role": "assistant", "content": content, "tool_calls": tcs, **(R.assistant_extra() if hasattr(R, "assistant_extra") else {})})
        for tc, c in zip(tcs, calls):
            res = suite.run_tool(env, c["name"], c["arguments"])
            transcript[-1].setdefault("results", []).append(res)
            msgs.append({"role": "tool", "tool_call_id": tc["id"], "name": c["name"], "content": json.dumps(res)})
        if same >= LOOP_REPEATS:
            stop = "loop"
            break
        if sum(c.get("gen_tokens", 0) for c in calls_st) >= max_job_tokens:
            stop = "token_cap"
            break
    score, note = suite.grade(t, final, env)
    if hasattr(suite, "end_state"):
        end = suite.end_state(env)
    else:
        end = {"orders": {k: v["status"] for k, v in env["orders"].items()}, "new_orders": [v for v in env["orders"].values() if v.get("created")],
               "replies": env["replies"], "sms": env["sms"], "pos": env["pos"], "files": env["files"], "seo": env["seo"],
               "labels": {k: v["label"] for k, v in env["inbox"].items()}}
    return {"score": score, "note": note, "answer": final, "raw": transcript, "end_state": end, "calls": calls_st,
            "rounds": len(transcript), "stop": stop}


# ------------------------------------------------------------------ results
def write_results(run_dir, meta):
    rows = [json.loads(l) for l in (run_dir / "raw.jsonl").read_text().splitlines() if l.strip()]
    jobs = []
    for r in rows:
        jobs.append({"id": r["id"], "cat": r["cat"], "score": round(r["score"], 4), "pass": r["score"] >= 0.999,
                     "note": r["note"], "stop": r.get("stop"), "rounds": r.get("rounds"),
                     "gen_tokens": sum(c.get("gen_tokens", 0) for c in r["calls"]),
                     "prompt_tokens": sum(c.get("prompt_tokens", 0) for c in r["calls"]),
                     "secs": r["secs"], "peak_gb": max([c.get("peak_gb") or 0 for c in r["calls"]] or [0])})
    by = {}
    for j in jobs:
        by.setdefault(j["cat"], []).append(j["score"])
    out = {**meta, "jobs_done": len(jobs), "jobs_total": meta["jobs_total"],
           "score_pct": round(100 * sum(j["score"] for j in jobs) / max(1, meta["jobs_total"]), 2),
           "passed": sum(j["pass"] for j in jobs),
           "by_category_pct": {c: round(100 * sum(v) / len(v), 2) for c, v in by.items()},
           "total_gen_tokens": sum(j["gen_tokens"] for j in jobs), "total_secs": round(sum(j["secs"] for j in jobs), 1),
           "note": "taste jobs here are code checks only; judge.py adds the blind judge score", "jobs": jobs}
    (run_dir / "results.json").write_text(json.dumps(out, indent=1))
    return out


def worker(a, run_dir):
    tasks = tasks_load()
    if a.only:
        keep = set(a.only.split(","))
        tasks = [t for t in tasks if t["id"] in keep]
    raw = run_dir / "raw.jsonl"
    done = {json.loads(l)["id"] for l in raw.read_text().splitlines() if l.strip()} if raw.exists() else set()
    # each model runs at its fullest capability: big caps, time is not the point
    mt, tt = a.max_tokens, a.tool_turn_tokens
    t0 = time.time()
    if a.stub:
        R = StubRunner(mt, tt)
    else:
        R = (Qwen4Runner if is_qwen4(a.model_path) else MlxRunner)(a.model_path, sampling_from(Path(a.model_path) / "generation_config.json"), ({"reasoning_effort": (float(a.reasoning_effort) if a.reasoning_effort.replace(".", "", 1).isdigit() else a.reasoning_effort)} if a.reasoning_effort else CFG.get("template_kwargs", {})), mt, tt)
    meta = {"name": a.name, "suite": SUITE, "model_path": a.model_path, "sampling": R.sampling, "template_kwargs": R.tk, "tool_parser": R.parser,
            "caps": {"max_tokens": mt, "tool_turn_tokens": tt, "max_turns": a.max_turns, "max_job_tokens": a.max_job_tokens,
                     "loop_repeats": LOOP_REPEATS}, "jobs_total": len(tasks), "date": time.strftime("%Y-%m-%dT%H:%M"),
            **getattr(R, "meta_extra", {})}
    log("loaded %s in %.0fs sampling=%s template_kwargs=%s parser=%s" % (a.name, time.time() - t0, R.sampling, R.tk, R.parser), run_dir)
    for i, t in enumerate(tasks):
        if t["id"] in done:
            continue
        (run_dir / "progress.json").write_text(json.dumps({"done": len(done), "total": len(tasks), "current": t["id"], "since": time.time()}))
        t1 = time.time()
        try:
            res = run_job(R, t, a.max_turns, a.max_job_tokens)
        except Exception as e:  # a crash on one job scores 0 for that job, the run goes on
            res = {"score": 0.0, "note": "error %r" % (e,), "answer": "", "raw": "", "calls": [], "rounds": 0, "stop": "error"}
        res.update({"id": t["id"], "cat": t["cat"], "secs": round(time.time() - t1, 1)})
        with raw.open("a") as f:
            f.write(json.dumps(res) + "\n")
        done.add(t["id"])
        gt = sum(c.get("gen_tokens", 0) for c in res["calls"])
        log("%-26s %-6s score=%.2f %-34s %6d tok %5.0fs %s" % (t["id"], t["cat"], res["score"], res["note"][:34], gt, res["secs"], res["stop"]), run_dir)
        write_results(run_dir, meta)
    (run_dir / "progress.json").write_text(json.dumps({"done": len(done), "total": len(tasks), "current": None}))
    out = write_results(run_dir, meta)
    log("FINISHED %s: %.1f%%, %d/%d passed, %d gen tokens, %.0fs" % (a.name, out["score_pct"], out["passed"], out["jobs_total"],
                                                                  out["total_gen_tokens"], out["total_secs"]), run_dir)


# ------------------------------------------------------------------ optional machine hooks (no-ops unless configured)
@contextlib.contextmanager
def bigjob(run_dir):
    """If $RACE_BIGJOB_CMD is set, run `CMD start` before the worker and `CMD end` after (e.g. pause other GPU jobs)."""
    exe = os.environ.get("RACE_BIGJOB_CMD")
    if not exe:
        yield
        return
    for attempt in range(6):
        r = subprocess.run([exe, "start"], capture_output=True, text=True)
        log("bigjob start: " + (r.stdout + r.stderr).strip().replace("\n", " | ")[:300], run_dir)
        if r.returncode == 0:
            break
        time.sleep(120)
    else:
        raise SystemExit("STOP: `%s start` kept failing; nothing was run" % exe)
    try:
        yield
    finally:
        r = subprocess.run([exe, "end"], capture_output=True, text=True)
        log("bigjob end: " + (r.stdout + r.stderr).strip().replace("\n", " | ")[:300], run_dir)


def reserve(gb, run_dir):
    """If $RACE_MEM_CLIENT_DIR holds a mem_client.py, reserve unified memory through it; otherwise do nothing."""
    d = os.environ.get("RACE_MEM_CLIENT_DIR")
    if not d:
        return contextlib.nullcontext()
    sys.path.insert(0, d)
    try:
        from mem_client import reserve as r
        return r("model-race-%s" % run_dir.name, gb, timeout=3600, ttl=1800)
    except Exception as e:
        log("mem_client unavailable (%r), running without a reservation" % (e,), run_dir)
        return contextlib.nullcontext()


def model_gb(path):
    tot = 0
    for root, _, files in os.walk(path, followlinks=True):
        for f in files:
            if f.endswith((".safetensors", ".npz", ".bin")):
                tot += os.path.getsize(os.path.join(root, f))
    return tot / 1e9


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model-path", default="")
    ap.add_argument("--name", required=True)
    ap.add_argument("--only", default="")
    ap.add_argument("--max-turns", type=int, default=30)
    ap.add_argument("--max-job-tokens", type=int, default=160000)
    ap.add_argument("--max-tokens", type=int, default=32768)
    ap.add_argument("--tool-turn-tokens", type=int, default=16384)
    ap.add_argument("--reasoning-effort", default="", help="the model's own top setting (published runs: Qwen4 and DaisyRose xhigh, Inkling 0.99)")
    ap.add_argument("--stub", action="store_true", help="no model: replay scripted solutions (plumbing test)")
    ap.add_argument("--no-bigjob", action="store_true", help="skip the optional RACE_BIGJOB_CMD / RACE_MEM_CLIENT_DIR hooks")
    ap.add_argument("--python", default=PY, help="python with mlx-vlm installed, used for the model worker (default $RACE_PYTHON or this one)")
    ap.add_argument("--runs-dir", default=str(RUNS), help="where runs/NAME/ folders go (default ./runs)")
    ap.add_argument("--suite", default="biz", choices=["biz", "biz2"], help="biz = round 1 (default), biz2 = round 2 (harder)")
    ap.add_argument("--worker", action="store_true", help=argparse.SUPPRESS)
    a = ap.parse_args()
    use_suite(a.suite)
    if not a.stub and not (a.model_path and Path(a.model_path, "config.json").exists()):
        raise SystemExit("--model-path must be a model folder with config.json")
    a.runs_dir = str(Path(a.runs_dir).expanduser().resolve())
    run_dir = Path(a.runs_dir) / a.name
    run_dir.mkdir(parents=True, exist_ok=True)
    if a.worker:
        return worker(a, run_dir)
    tasks_load()  # build inputs before the model takes the memory
    cmd = [a.python, str(Path(__file__).resolve()), "--worker", "--model-path", a.model_path, "--name", a.name, "--runs-dir", a.runs_dir,
           "--max-turns", str(a.max_turns), "--max-job-tokens", str(a.max_job_tokens),
           "--max-tokens", str(a.max_tokens), "--tool-turn-tokens", str(a.tool_turn_tokens)] + (["--reasoning-effort", a.reasoning_effort] if a.reasoning_effort else []) + (["--only", a.only] if a.only else []) + (["--stub"] if a.stub else []) + ["--suite", a.suite]
    gb = (model_gb(a.model_path) if a.model_path else 0) * 1.1 + 12
    log("race %s: %s (%.0f GB weights, reserving %.0f GB)" % (a.name, a.model_path, gb / 1.1 - 12 / 1.1, gb), run_dir)
    ctx = contextlib.nullcontext() if a.no_bigjob else bigjob(run_dir)
    with ctx:
        with (contextlib.nullcontext() if a.no_bigjob else reserve(gb, run_dir)):
            rc = subprocess.run(cmd, cwd=str(HERE)).returncode
    log("worker exit %d" % rc, run_dir)
    sys.exit(rc)


if __name__ == "__main__":
    main()
