"""Basalt tuning driver: restart basalt serve with CLI overrides, run bench-api, stop.

Usage: python basalt_tune.py [--only name1,name2] [--no-long]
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

# name, extra CLI args
VARIANTS = [
    ("dflash2", ["--drafter", "dflash2"]),
    ("dmtp", ["--drafter", "dmtp"]),
    ("kv-nvfp4", ["--kv", "nvfp4"]),
    ("reserve384", ["--vram-reserve-mib", "384"]),
    ("pool16", ["--pool-workers", "16"]),
    ("adapt32", ["--adapt-swaps", "32", "--adapt-decay", "0.98"]),
    ("base-mtp", []),
    ("adapt64", ["--adapt-swaps", "64", "--adapt-decay", "0.98"]),
    ("adapt32e3", ["--adapt-every", "3", "--adapt-swaps", "32", "--adapt-decay", "0.98"]),
    ("adapt32r384", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "384"]),
    ("adapt32kv4", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--kv", "nvfp4"]),
    ("adapt32p8", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--pool-workers", "8"]),
    ("adapt64r384", ["--adapt-swaps", "64", "--adapt-decay", "0.98", "--vram-reserve-mib", "384"]),
    ("adapt32r256", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256"]),
    ("adapt32r384kv4", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "384", "--kv", "nvfp4"]),
    ("adapt32r384p8", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "384", "--pool-workers", "8"]),
    ("adapt32r384p12", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "384", "--pool-workers", "12"]),
    ("adapt32r384s12", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "384", "--spec", "12"]),
    ("adapt32r256kv4", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4"]),
    ("adapt64r256kv4", ["--adapt-swaps", "64", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4"]),
    ("a32r256kv4p8", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4", "--pool-workers", "8"]),
    ("a32r256kv4s12", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4", "--spec", "12"]),
    ("a32r256kv4s6", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4", "--spec", "6"]),
    ("a32r256kv4sd0", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4", "--suffix-draft", "0"]),
    ("a32r256kv4s4", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4", "--spec", "4"]),
    ("a32r256kv4s5", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4", "--spec", "5"]),
    ("a32r256kv4p12", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4", "--pool-workers", "12"]),
    ("a32r256kv4e2", ["--adapt-every", "2", "--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4", "--spec", "6"]),
    ("a32r256kv4s6b", ["--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4", "--spec", "6"]),
    ("base-b", []),
    ("e2-b", ["--adapt-every", "2", "--adapt-swaps", "32", "--adapt-decay", "0.98", "--vram-reserve-mib", "256", "--kv", "nvfp4", "--spec", "6"]),
]


def http_json(url, timeout=3):
    op = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with op.open(url, timeout=timeout) as r:
        return json.loads(r.read())


def health():
    try:
        return http_json(f"http://127.0.0.1:{PORT}/health")
    except Exception:
        return None


def kill_basalt():
    ps = (
        "Get-CimInstance Win32_Process | Where-Object { ($_.Name -eq 'basalt.exe' -or $_.Name -eq 'python.exe') "
        "-and $_.CommandLine -and ($_.CommandLine -match 'basalt') -and $_.ProcessId -ne $PID "
        "-and $_.CommandLine -notmatch 'basalt_tune' } | ForEach-Object { "
        "try { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue } catch {} }"
    )
    subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True)
    time.sleep(2)


def start_variant(name, extra):
    log = os.path.join(LOGDIR, f"basalt-serve-{name}.log")
    lf = open(log, "wb")
    p = subprocess.Popen([EXE, "serve", "--config", CFG, *extra], cwd=DIR,
                         stdout=lf, stderr=subprocess.STDOUT)
    return p, log, lf


def wait_loaded(timeout=240):
    t0 = time.time()
    while time.time() - t0 < timeout:
        h = health()
        if h and h.get("loaded"):
            return True, time.time() - t0
        time.sleep(2)
    return False, time.time() - t0


def bench(label, tokens, n, discard, max_tokens=256, effort="low"):
    env = os.environ.copy()
    env["QWEN4_API"] = f"http://127.0.0.1:{PORT}/v1/chat/completions"
    env["QWEN4_MODEL"] = "qwen4"
    r = subprocess.run([BPY, BENCH, "--label", label, "--tokens", str(tokens), "--n", str(n),
                        "--discard", str(discard), "--max-tokens", str(max_tokens),
                        "--effort", effort, "--temp", "0", "--seed", "42"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=1800, env=env)
    out = r.stdout + "\n" + r.stderr
    m = re.search(r"median decode tps @ \S+: ([\d.]+)\s+\(min ([\d.]+) / max ([\d.]+)\)", out)
    if not m:
        return {"ok": False, "tail": out[-500:]}
    rows = []
    for line in out.splitlines():
        line = line.strip()
        if line.startswith("{"):
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
    return {"ok": True, "median": float(m.group(1)), "min": float(m.group(2)),
            "max": float(m.group(3)), "rows": rows}


def log_stats(log):
    try:
        txt = open(log, encoding="utf-8", errors="replace").read()
    except Exception:
        return {}
    dones = [l for l in txt.splitlines() if "s1 done" in l]
    if not dones:
        return {}
    last = dones[-1]
    hit = re.search(r"hit=([\d.]+)%", last)
    acc = re.search(r"acc=(\d+)%", last)
    pcie = re.search(r"pcie=([\d.]+)%", last)
    ssd = re.search(r"ssd=([\d.]+)%", last)
    dl = re.search(r"dl=([\d.]+)", last)
    loaded = [l for l in txt.splitlines() if "loaded " in l and "GiB" in l]
    return {"hit_pct": hit.group(1) if hit else None, "acc_pct": acc.group(1) if acc else None,
            "pcie_pct": pcie.group(1) if pcie else None, "ssd_pct": ssd.group(1) if ssd else None,
            "dl": dl.group(1) if dl else None, "loaded_line": loaded[-1] if loaded else ""}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", default="")
    ap.add_argument("--no-long", action="store_true")
    ap.add_argument("--long-n", type=int, default=8)
    ap.add_argument("--short-n", type=int, default=6)
    ap.add_argument("--discard-long", type=int, default=4)
    a = ap.parse_args()
    only = {s.strip() for s in a.only.split(",") if s.strip()}
    results = {}
    for name, extra in VARIANTS:
        if only and name not in only:
            continue
        print(f"\n===== {name}  {extra}", flush=True)
        kill_basalt()
        p, log, lf = start_variant(name, extra)
        ok, dt = wait_loaded()
        print(f"  loaded={ok} in {dt:.0f}s", flush=True)
        if not ok:
            lf.close()
            try:
                print(open(log, encoding="utf-8", errors="replace").read()[-1500:])
            except Exception:
                pass
            results[name] = {"ok": False}
            continue
        s = bench(f"b-{name}-short", 100, a.short_n, 1)
        print(f"  SHORT median={s.get('median')} [{s.get('min')}..{s.get('max')}]", flush=True)
        r = {"short": s}
        if not a.no_long:
            l = bench(f"b-{name}-long", 42000, a.long_n, a.discard_long)
            print(f"  LONG  median={l.get('median')} [{l.get('min')}..{l.get('max')}]", flush=True)
            r["long"] = l
        r["stats"] = log_stats(log)
        print("  stats:", r["stats"], flush=True)
        results[name] = r
        lf.close()
        kill_basalt()
    print("\n===== SUMMARY =====")
    for k, v in results.items():
        if v.get("ok", True) and "short" in v:
            print(f"{k:16} short={v['short'].get('median')} long={v.get('long',{}).get('median')} stats={v.get('stats')}")
        else:
            print(k, "FAILED")
    outp = os.path.join(LOGDIR, "basalt-tune-results.json")
    old = {}
    if os.path.exists(outp):
        try:
            old = json.load(open(outp, encoding="utf-8"))
        except Exception:
            old = {}
    old.update(results)
    open(outp, "w", encoding="utf-8").write(json.dumps(old, ensure_ascii=False, indent=1))
    print("saved", outp)


if __name__ == "__main__":
    main()
