"""Cold-prefill (TTFT) AB driver: starts basalt via basalt_tune2 helpers, calls bench-api.py --nonce.

Spec JSON: [{"name": "...", "copy_exe": "...", "args": [...]}, ...]
Each arm runs bench-api with a fresh random prefix per request, so every request is a cold prompt read.
Writes C:\\Qwen4-Basalt\\logs\\prefill-ab-results.json and prints per-arm median ttft/prefill.
"""
import argparse
import json
import os
import re
import shutil
import statistics
import subprocess
import sys
import time

sys.path.insert(0, r"C:\Qwen4-Basalt")
import basalt_tune2 as bt
import basalt_ab as ba

OUT = r"C:\Qwen4-Basalt\logs\prefill-ab-results.json"


def bench_cold(label, tokens, n, max_tokens=16, effort="low", timeout=3600):
    env = os.environ.copy()
    env["QWEN4_API"] = "http://127.0.0.1:%d/v1/chat/completions" % bt.PORT
    env["QWEN4_MODEL"] = bt.MODEL
    env["PYTHONIOENCODING"] = "utf-8"
    t0 = time.time()
    r = subprocess.run([bt.BPY, bt.BENCH, "--label", label, "--tokens", str(tokens), "--n", str(n),
                        "--discard", "0", "--max-tokens", str(max_tokens), "--effort", effort,
                        "--temp", "0", "--seed", "42", "--nonce"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout, env=env)
    dt = time.time() - t0
    rows = []
    for line in r.stdout.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    if not rows:
        return {"ok": False, "tail": (r.stdout + r.stderr)[-800:], "wall_s": round(dt, 1)}
    tt = [x["ttft_s"] for x in rows]
    pf = [x["prefill_tps"] for x in rows]
    return {"ok": True, "ttft_med": round(statistics.median(tt), 2), "ttft_all": tt,
            "prefill_med": round(statistics.median(pf), 1), "prefill_all": pf,
            "prompt_tokens": rows[0].get("prompt_tokens"), "rows": rows, "wall_s": round(dt, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--tokens", type=int, default=42000)
    ap.add_argument("--n", type=int, default=3)
    ap.add_argument("--max-tokens", type=int, default=16)
    ap.add_argument("--out", default=OUT)
    a = ap.parse_args()
    specs = json.load(open(a.spec, encoding="utf-8"))
    results = {}
    if os.path.exists(a.out):
        try:
            results = json.load(open(a.out, encoding="utf-8"))
        except Exception:
            results = {}
    for sp in specs:
        name = sp["name"]; extra = sp.get("args", [])
        print("\n===== %s exe=%s args=%s (%s)" % (name, os.path.basename(sp.get("copy_exe", "(current)")), " ".join(extra), time.strftime("%H:%M:%S")), flush=True)
        if sp.get("copy_exe"):
            shutil.copyfile(sp["copy_exe"], bt.EXE)
        bt.kill_basalt()
        p, log, lf, argv = bt.start_arm(name, extra)
        ok, dt = bt.wait_loaded()
        print("  loaded=%s in %.0fs" % (ok, dt), flush=True)
        r = {"arm": name, "args": extra, "loaded_s": round(dt, 1), "time": time.strftime("%Y-%m-%d %H:%M:%S")}
        if not ok:
            lf.close()
            print(open(log, encoding="utf-8", errors="replace").read()[-1200:])
            r["ok"] = False
            results[name] = r
            json.dump(results, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            continue
        res = bench_cold("pf-" + name, a.tokens, a.n, a.max_tokens)
        print("  %s" % json.dumps({k: v for k, v in res.items() if k not in ("rows", "tail")})[:600], flush=True)
        r.update(res)
        r["ok"] = bool(res.get("ok"))
        r["facts"] = bt.log_facts(log)
        results[name] = r
        lf.close()
        bt.kill_basalt()
        json.dump(results, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("\n===== PREFILL SUMMARY =====")
    for sp in specs:
        r = results.get(sp["name"])
        if not r or not r.get("ok"):
            print(sp["name"], "FAILED"); continue
        print("%-20s ttft=%ss prefill=%s tok/s tokens=%s  %s" % (sp["name"], r.get("ttft_med"), r.get("prefill_med"), r.get("prompt_tokens"), " ".join(sp.get("args", []))))
    print("saved", a.out)


if __name__ == "__main__":
    main()
