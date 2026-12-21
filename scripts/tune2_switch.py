"""Topic-switch robustness test for adapt-decay.

Starts basalt on 8090 with the e2 config (plus --adapt-decay 1.0 for the candidate), then:
  phase A: 10 requests with long Chinese filler prompt (bench-api prompt, 73727 tok)
  phase B: 8 requests with a different (English docs) prompt of similar length
  phase A2: 4 requests back on prompt A
Per request: decode tps, ttft; server log `s1 done` hit/acc for that request.
Arms: base, adec100 interleaved.
"""
import argparse
import importlib.util
import json
import os
import re
import sys
import time
import urllib.request

DIR = r"C:\Qwen4-Basalt"
sys.path.insert(0, DIR)
import basalt_tune2 as bt

BENCH = r"C:\Users\hhh\Desktop\本地部署\qwen4-bench\bench-api.py"
spec = importlib.util.spec_from_file_location("bench_api", BENCH)
bench_api = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bench_api)

DOCS = r"C:\Qwen4-Basalt\basalt-v0.10.0-windows-x64\docs\models\qwen4-35b-a3b.md"


def build_b(target_chars):
    base = open(DOCS, encoding="utf-8").read()
    q = "\n\nQuestion: Summarize how the MTP and DFlash2 drafters differ on this model, and write a short Python function to compute Fibonacci numbers.\n"
    parts = []
    n = 0
    while n < target_chars:
        parts.append(base)
        n += len(base)
    return "".join(parts)[:target_chars] + q


def stream_once(prompt, max_tokens, effort="low", temp=0.0, seed=42):
    body = {"model": "Qwen4-35B-A3B", "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "stream": True, "stream_options": {"include_usage": True},
            "reasoning_effort": effort, "temperature": temp, "seed": seed}
    req = urllib.request.Request("http://127.0.0.1:8090/v1/chat/completions",
                                 data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    ttft = None
    usage = {}
    chunks = 0
    with bench_api.OPENER.open(req, timeout=3600) as resp:
        for raw in resp:
            line = raw.decode("utf-8", "replace").strip()
            if not line.startswith("data:"):
                continue
            data = line[5:].strip()
            if data == "[DONE]":
                break
            try:
                obj = json.loads(data)
            except Exception:
                continue
            if obj.get("usage"):
                usage = obj["usage"]
            for ch in obj.get("choices") or []:
                d = ch.get("delta") or {}
                piece = d.get("content") or d.get("reasoning_content") or ""
                if piece and ttft is None:
                    ttft = time.perf_counter() - t0
            chunks += 1
    wall = time.perf_counter() - t0
    ct = usage.get("completion_tokens") or 0
    pt = usage.get("prompt_tokens") or 0
    decode = (ct - 1) / max(1e-6, wall - (ttft or 0)) if ct > 1 and ttft else 0.0
    return {"ttft_s": round(ttft or 0, 2), "wall_s": round(wall, 2), "pt": pt, "ct": ct,
            "decode_tps": round(decode, 1), "prefill_tps": round(pt / ttft, 0) if pt and ttft else 0}


def parse_new_dones(logpath, prev_count):
    txt = open(logpath, encoding="utf-8", errors="replace").read()
    lines = [l for l in txt.splitlines() if "s1 done" in l]
    new = lines[prev_count:]
    out = []
    for l in new:
        d = {}
        for k, pat in (("hit", r"hit=([\d.]+)%"), ("acc", r"acc=(\d+)%"), ("dl", r"dl=([\d.]+)"), ("tg", r"tg=(\d+)")):
            m = re.search(pat, l)
            if m:
                d[k] = float(m.group(1))
        out.append(d)
    return out, len(lines)


def run_arm(tag, extra, promptA, promptB, a_n, b_n, a2_n):
    bt.kill_basalt()
    # bt.start_arm writes to tune2-<name>.log and starts with config + --port 8090 + extra
    p, log, lf, argv = bt.start_arm("switch-" + tag, extra)
    ok, dt = bt.wait_loaded()
    print("\n===== %s %s loaded=%s %.0fs log=%s" % (tag, extra, ok, dt, log), flush=True)
    res = {"tag": tag, "extra": extra, "ok": ok, "loaded_s": round(dt, 1), "requests": []}
    if not ok:
        return res
    cnt = 0
    for phase, prompt, n in (("A", promptA, a_n), ("B", promptB, b_n), ("A2", promptA, a2_n)):
        for i in range(n):
            r = stream_once(prompt, 256)
            dones, cnt = parse_new_dones(log, cnt)
            if dones:
                r.update(dones[-1])
            r["phase"] = phase
            r["i"] = i + 1
            res["requests"].append(r)
            print("  %s#%02d tps=%6.1f ttft=%5.2fs hit=%s acc=%s dl=%s ct=%s" % (
                phase, i + 1, r["decode_tps"], r["ttft_s"], r.get("hit"), r.get("acc"), r.get("dl"), r["ct"]), flush=True)
    res["t"] = time.strftime("%Y-%m-%d %H:%M:%S")
    lf.close()
    bt.kill_basalt()
    return res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--a-n", type=int, default=10)
    ap.add_argument("--b-n", type=int, default=8)
    ap.add_argument("--a2-n", type=int, default=4)
    a = ap.parse_args()
    promptA = bench_api.build_prompt(42000)
    promptB = build_b(promptA.__len__())
    print("promptA chars=%d promptB chars=%d" % (len(promptA), len(promptB)), flush=True)
    outfile = r"C:\Qwen4-Basalt\logs\tune2-switch-results.json"
    results = []
    if os.path.exists(outfile):
        try:
            results = json.load(open(outfile, encoding="utf-8"))
        except Exception:
            results = []
    arms = [("base-1", []), ("adec100-1", ["--adapt-decay", "1.0"]),
            ("adec100-2", ["--adapt-decay", "1.0"]), ("base-2", [])]
    for tag, extra in arms:
        r = run_arm(tag, extra, promptA, promptB, a.a_n, a.b_n, a.a2_n)
        results.append(r)
        json.dump(results, open(outfile, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n===== SWITCH SUMMARY =====")
    for r in results:
        if not r.get("ok"):
            print(r["tag"], "FAILED")
            continue
        for phase in ("A", "B", "A2"):
            rs = [x for x in r["requests"] if x["phase"] == phase]
            tps = [x["decode_tps"] for x in rs]
            hits = [x.get("hit") for x in rs if x.get("hit") is not None]
            print("%-12s %-2s tps=%s hit=%s" % (r["tag"], phase, tps, hits))
    print("saved", outfile)


if __name__ == "__main__":
    main()
