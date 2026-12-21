"""Basalt tuning driver v2: restart basalt on test port 8090 with CLI overrides, run bench-api, record facts.

Usage: python basalt_tune2.py [--only name1,name2] [--no-long] [--short-n 6] [--long-n 8]
Results: C:\\Qwen4-Basalt\\logs\\tune2-results.json ; logs: C:\\Qwen4-Basalt\\logs\\tune2-<arm>.log
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
import urllib.request

DIR = r"C:\Qwen4-Basalt\basalt-v0.10.0-windows-x64"
EXE = os.path.join(DIR, "bin", "basalt.exe")
CFG = r"C:\Qwen4-Basalt\basalt_config.json"
LOGDIR = r"C:\Qwen4-Basalt\logs"
BENCH = r"C:\Users\hhh\Desktop\本地部署\qwen4-bench\bench-api.py"
BPY = r"C:\Users\hhh\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\python\python.exe"
PORT = 8090
MODEL = "Qwen4-35B-A3B"
RESULTP = os.path.join(LOGDIR, "tune2-results.json")

# name, extra CLI args (on top of basalt_config.json, which is the e2 production recipe)
ARMS = [
    ("r4-adec100", ["--adapt-decay", "1.0"]),
    ("r4-kvres20k", ["--adapt-decay", "1.0", "--kv-resident", "20480"]),
    ("r4-tail9", ["--adapt-decay", "1.0", "--route-tail-skip", "9"]),
    ("r4-pfs40", ["--adapt-decay", "1.0", "--prefill-cpu-share", "0.4"]),
    ("r4-adec100b", ["--adapt-decay", "1.0"]),
    ("r4-kvres20kb", ["--adapt-decay", "1.0", "--kv-resident", "20480"]),
    ("r4-tail9b", ["--adapt-decay", "1.0", "--route-tail-skip", "9"]),
    ("r4-adec100c", ["--adapt-decay", "1.0"]),
]


def http_json(url, timeout=3):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with op.open(url, timeout=timeout) as r:
        return json.loads(r.read())


def health():
    try:
        return http_json("http://127.0.0.1:%d/health" % PORT)
    except Exception:
        return None


def kill_basalt():
    ps = ("Get-Process basalt -ErrorAction SilentlyContinue | ForEach-Object { "
          "try { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue } catch {} }")
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True)
    # wait for port to clear and basalt processes to exit
    for _ in range(30):
        ok = True
        try:
            r = subprocess.run(["powershell", "-NoProfile", "-Command",
                                "(Get-Process basalt -ErrorAction SilentlyContinue | Measure-Object).Count"],
                               capture_output=True, text=True)
            if r.stdout.strip() != "0":
                ok = False
        except Exception:
            pass
        if ok:
            break
        time.sleep(1)
    time.sleep(1.0)


def start_arm(name, extra):
    log = os.path.join(LOGDIR, "tune2-%s.log" % name)
    lf = open(log, "wb")
    argv = [EXE, "serve", "--config", CFG, "--port", str(PORT)] + list(extra)
    p = subprocess.Popen(argv, cwd=DIR, stdout=lf, stderr=subprocess.STDOUT)
    return p, log, lf, argv


def wait_loaded(timeout=240):
    t0 = time.time()
    while time.time() - t0 < timeout:
        h = health()
        if h and h.get("loaded"):
            return True, time.time() - t0
        time.sleep(2)
    return False, time.time() - t0


def bench(label, tokens, n, discard, max_tokens=256, effort="low", timeout=2400):
    env = os.environ.copy()
    env["QWEN4_API"] = "http://127.0.0.1:%d/v1/chat/completions" % PORT
    env["QWEN4_MODEL"] = MODEL
    env["PYTHONIOENCODING"] = "utf-8"
    t0 = time.time()
    r = subprocess.run([BPY, BENCH, "--label", label, "--tokens", str(tokens), "--n", str(n),
                        "--discard", str(discard), "--max-tokens", str(max_tokens),
                        "--effort", effort, "--temp", "0", "--seed", "42"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=timeout, env=env)
    dt = time.time() - t0
    out = r.stdout + "\n" + r.stderr
    m = re.search(r"median decode tps @ \S+: ([\d.]+)\s+\(min ([\d.]+) / max ([\d.]+)\)", out)
    if not m:
        return {"ok": False, "tail": out[-800:], "wall_s": round(dt, 1)}
    rows = []
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    mp = re.search(r"median prefill tps @ \S+: ([\d.]+)", out)
    return {"ok": True, "median": float(m.group(1)), "min": float(m.group(2)),
            "max": float(m.group(3)), "med_prefill": float(mp.group(1)) if mp else None,
            "rows": rows, "wall_s": round(dt, 1), "out": out[-1500:]}


def log_facts(logpath):
    try:
        txt = open(logpath, encoding="utf-8", errors="replace").read()
    except Exception:
        return {}
    lines = txt.split("\n")
    facts = {}
    for ln in lines:
        s = ln.replace("[server] ", "").strip()
        if re.match(r"^qwen4\s+kv=", s):
            facts["config_line"] = s[:600]
        if "loaded " in s and "GiB" in s:
            facts["loaded_line"] = s
        if s.startswith("auto     ram-experts") or s.startswith("ram      floor") or s.startswith("kv       ") or s.startswith("slots    "):
            facts.setdefault("memory", []).append(s)
        if "warning" in s.lower() and "AVX-512" not in s:
            facts.setdefault("warnings", []).append(s[:300])
        if s.startswith("thinking budget"):
            pass
    dones = [l for l in lines if "s1 done" in l]
    stats = []
    for last in dones[-20:]:
        d = {}
        for k, pat in (("hit", r"hit=([\d.]+)%"), ("acc", r"acc=(\d+)%"), ("dl", r"dl=([\d.]+)"),
                       ("ssd", r"ssd=([\d.]+)%"), ("pcie", r"pcie=([\d.]+)%")):
            mm = re.search(pat, last)
            if mm:
                d[k] = mm.group(1)
        stats.append(d)
    facts["last_dones"] = stats[-8:]
    return facts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--no-long", action="store_true")
    ap.add_argument("--long-n", type=int, default=8)
    ap.add_argument("--short-n", type=int, default=6)
    ap.add_argument("--discard-long", type=int, default=4)
    ap.add_argument("--discard-short", type=int, default=1)
    a = ap.parse_args()
    only = {s.strip() for s in a.only.split(",") if s.strip()}
    results = {}
    if os.path.exists(RESULTP):
        try:
            results = json.load(open(RESULTP, encoding="utf-8"))
        except Exception:
            results = {}
    for name, extra in ARMS:
        if only and name not in only:
            continue
        print("\n===== %s  %s  (%s)" % (name, " ".join(extra) or "(config only)", time.strftime("%H:%M:%S")), flush=True)
        kill_basalt()
        p, log, lf, argv = start_arm(name, extra)
        ok, dt = wait_loaded()
        print("  loaded=%s in %.0fs" % (ok, dt), flush=True)
        r = {"arm": name, "extra": extra, "time": time.strftime("%Y-%m-%d %H:%M:%S"), "loaded_s": round(dt, 1)}
        if not ok:
            lf.close()
            try:
                print(open(log, encoding="utf-8", errors="replace").read()[-1500:])
            except Exception:
                pass
            r["ok"] = False
            results[name] = r
            try:
                p.kill()
            except Exception:
                pass
            continue
        s = bench("t2-%s-short" % name, 100, a.short_n, a.discard_short)
        print("  SHORT median=%s [%s..%s] wall=%ss" % (s.get("median"), s.get("min"), s.get("max"), s.get("wall_s")), flush=True)
        r["short"] = s
        if not a.no_long:
            l = bench("t2-%s-long" % name, 42000, a.long_n, a.discard_long)
            print("  LONG  median=%s [%s..%s] wall=%ss" % (l.get("median"), l.get("min"), l.get("max"), l.get("wall_s")), flush=True)
            r["long"] = l
        r["facts"] = log_facts(log)
        print("  facts: %s" % json.dumps({k: v for k, v in r["facts"].items() if k != "last_dones"}).encode("ascii", "backslashreplace").decode()[:500], flush=True)
        r["ok"] = True
        results[name] = r
        lf.close()
        kill_basalt()
        json.dump(results, open(RESULTP, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print("\n===== SUMMARY =====")
    for name, extra in ARMS:
        if name not in results or not results[name].get("ok"):
            continue
        r = results[name]
        print("%-10s short=%-6s long=%-6s  %s" % (name, r.get("short", {}).get("median"), r.get("long", {}).get("median"), " ".join(extra)), flush=True)
    print("saved", RESULTP)


if __name__ == "__main__":
    main()
