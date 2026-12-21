"""Generic AB runner: per-arm exe swap + basalt_tune2 measurement pieces.

Spec JSON: [{"name": "x", "copy_exe": "C:\\...\\some.exe", "args": ["--flag", "v"]}, ...]
The exe is copied over the release bin (bt.EXE) before the arm starts, so the serve launcher finds .venv next to it.
Results merge into C:\\Qwen4-Basalt\\logs\\ab-results.json.
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time

sys.path.insert(0, r"C:\Qwen4-Basalt")
import basalt_tune2 as bt

DEFAULT_OUT = r"C:\Qwen4-Basalt\logs\ab-results.json"


def engine_cpu_seconds():
    """CPU seconds of the engine process (basalt.exe --serve ...), via WMI."""
    ps = ("(Get-CimInstance Win32_Process -Filter \"Name='basalt.exe'\" | Where-Object { $_.CommandLine -match '--serve' } "
          "| ForEach-Object { $p=Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue; if($p){$p.CPU} }) -join ','")
    try:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=30).stdout.strip()
        return sum(float(x) for x in out.split(",") if x.strip())
    except Exception:
        return None


def set_engine_affinity(mask):
    """Set ProcessorAffinity of the engine process (basalt.exe --serve ...) to mask (e.g. 0xFFF = P-cores 0-11)."""
    ps = ("(Get-CimInstance Win32_Process -Filter \"Name='basalt.exe'\" | Where-Object { $_.CommandLine -match '--serve' } "
          "| ForEach-Object { $p=Get-Process -Id $_.ProcessId -ErrorAction SilentlyContinue; if($p){ try{$p.ProcessorAffinity=[IntPtr]%d; 'ok '+$_.ProcessId}catch{'err '+$_} } })" % int(mask))
    try:
        return subprocess.run(["powershell", "-NoProfile", "-Command", ps], capture_output=True, text=True, timeout=60).stdout.strip()
    except Exception as e:
        return "affinity err %r" % e


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--spec", required=True)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--short-n", type=int, default=6)
    ap.add_argument("--long-n", type=int, default=8)
    ap.add_argument("--discard-short", type=int, default=1)
    ap.add_argument("--discard-long", type=int, default=4)
    ap.add_argument("--no-short", action="store_true")
    ap.add_argument("--no-long", action="store_true")
    a = ap.parse_args()

    specs = json.load(open(a.spec, encoding="utf-8"))
    results = {}
    if os.path.exists(a.out):
        try:
            results = json.load(open(a.out, encoding="utf-8"))
        except Exception:
            results = {}
    for sp in specs:
        name = sp["name"]
        extra = sp.get("args", [])
        t0 = time.time()
        print("\n===== %s  exe=%s  args=%s  (%s)" % (
            name, os.path.basename(sp.get("copy_exe", "(current)")), " ".join(extra), time.strftime("%H:%M:%S")), flush=True)
        if sp.get("config"):
            bt.CFG = sp["config"]
        if sp.get("copy_exe"):
            shutil.copyfile(sp["copy_exe"], bt.EXE)
        bt.kill_basalt()
        p, log, lf, argv = bt.start_arm(name, extra)
        ok, dt = bt.wait_loaded()
        print("  loaded=%s in %.0fs" % (ok, dt), flush=True)
        r = {"arm": name, "exe": sp.get("copy_exe", ""), "extra": extra, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
             "loaded_s": round(dt, 1)}
        if not ok:
            lf.close()
            try:
                print(open(log, encoding="utf-8", errors="replace").read()[-1500:])
            except Exception:
                pass
            r["ok"] = False
            results[name] = r
            json.dump(results, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
            try:
                p.kill()
            except Exception:
                pass
            continue
        if sp.get("affinity_mask"):
            print("  affinity: %s" % set_engine_affinity(sp["affinity_mask"]), flush=True)
            time.sleep(1)
        if not a.no_short:
            c0 = engine_cpu_seconds()
            s = bt.bench("ab-%s-short" % name, 100, a.short_n, a.discard_short)
            c1 = engine_cpu_seconds()
            if c0 is not None and c1 is not None and s.get("wall_s"):
                r["short_cpu_cores"] = round((c1 - c0) / s["wall_s"], 2)
            print("  SHORT median=%s [%s..%s] wall=%ss cores=%s" % (s.get("median"), s.get("min"), s.get("max"), s.get("wall_s"), r.get("short_cpu_cores")), flush=True)
            r["short"] = s
        if not a.no_long:
            c0 = engine_cpu_seconds()
            l = bt.bench("ab-%s-long" % name, 42000, a.long_n, a.discard_long)
            c1 = engine_cpu_seconds()
            if c0 is not None and c1 is not None and l.get("wall_s"):
                r["long_cpu_cores"] = round((c1 - c0) / l["wall_s"], 2)
            print("  LONG  median=%s [%s..%s] wall=%ss cores=%s" % (l.get("median"), l.get("min"), l.get("max"), l.get("wall_s"), r.get("long_cpu_cores")), flush=True)
            r["long"] = l
        r["facts"] = bt.log_facts(log)
        r["ok"] = True
        r["elapsed_s"] = round(time.time() - t0, 1)
        results[name] = r
        lf.close()
        bt.kill_basalt()
        json.dump(results, open(a.out, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    print("\n===== AB SUMMARY =====", flush=True)
    for sp in specs:
        name = sp["name"]
        r = results.get(name)
        if not r or not r.get("ok"):
            print(name, "FAILED")
            continue
        print("%-24s short=%-6s long=%-6s %s" % (name,
              r.get("short", {}).get("median"), r.get("long", {}).get("median"), " ".join(sp.get("args", []))), flush=True)
    print("saved", a.out, flush=True)


if __name__ == "__main__":
    main()
