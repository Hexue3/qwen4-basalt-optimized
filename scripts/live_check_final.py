"""Final live check on 8051: short + long bench, engine CPU cores."""
import json, os, subprocess, sys, time
sys.path.insert(0, r"C:\Qwen4-Basalt")
import basalt_ab as ba
import basalt_tune2 as bt

env = os.environ.copy()
env["QWEN4_API"] = "http://127.0.0.1:8051/v1/chat/completions"
env["QWEN4_MODEL"] = "Qwen4-35B-A3B"
env["PYTHONIOENCODING"] = "utf-8"
res = {}
for label, tokens, n, disc in (("short", 100, 6, 1), ("long", 42000, 8, 4)):
    c0 = ba.engine_cpu_seconds(); t0 = time.time()
    r = subprocess.run([bt.BPY, bt.BENCH, "--label", "final-" + label, "--tokens", str(tokens), "--n", str(n),
                        "--discard", str(disc), "--max-tokens", "256", "--effort", "low", "--temp", "0", "--seed", "42"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace", env=env, timeout=2400)
    wall = time.time() - t0
    c1 = ba.engine_cpu_seconds()
    out = r.stdout + r.stderr
    tail = [l for l in out.splitlines() if "median decode tps" in l or "median prefill tps" in l]
    cores = round((c1 - c0) / wall, 2)
    print(label, tail, "cores=" + str(cores))
    res[label] = {"tail": tail, "cpu_cores": cores, "wall_s": round(wall, 1)}
json.dump(res, open(r"C:\Qwen4-Basalt\logs\live-check-final.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1)
