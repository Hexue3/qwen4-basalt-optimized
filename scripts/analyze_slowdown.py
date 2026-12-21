import re, statistics, sys

e = r"C:\Users\hhh\.cache\basalt\2b6e2668d86e1b56\engine.log"
lines = open(e, encoding="utf-8", errors="replace").read().splitlines()


def parse(window_prefixes):
    rows = []
    for ln in lines:
        if not any(ln.startswith(p) for p in window_prefixes):
            continue
        m = re.search(r"prompt (\d+) tokens = (\d+) reused \+ (\d+) read in (\d+) ms \(([\d.]+) tok/s\).*?(\d+) generated in (\d+) ms \(([\d.]+) tok/s\), drafts accepted (\d+) of (\d+)", ln)
        if m:
            rows.append({"pt": int(m.group(1)), "reused": int(m.group(2)), "read": int(m.group(3)), "read_ms": int(m.group(4)),
                         "gen": int(m.group(6)), "gen_ms": int(m.group(7)), "tps": float(m.group(8)),
                         "acc": int(m.group(9)), "off": int(m.group(10))})
    return rows


for label, pref in (("OLD 12-20 21:00-23:59", ("12-20 21:", "12-20 22:", "12-20 23:")),
                    ("NEW 12-21 07:14-07:32", ("12-21 07:1", "12-21 07:2", "12-21 07:3"))):
    rs = parse(pref)
    print("\n==", label, "requests:", len(rs))
    if not rs: continue
    tot_gen = sum(r["gen"] for r in rs); tot_ms = sum(r["gen_ms"] for r in rs)
    tot_acc = sum(r["acc"] for r in rs); tot_off = sum(r["off"] for r in rs)
    tot_read = sum(r["read"] for r in rs); tot_read_ms = sum(r["read_ms"] for r in rs)
    tot_reused = sum(r["reused"] for r in rs)
    print("  weighted gen tps = %.1f  (gen %d tok / %.1f s)" % (tot_gen / (tot_ms / 1000.0), tot_gen, tot_ms / 1000.0))
    print("  drafts accepted = %d / %d = %.1f%%" % (tot_acc, tot_off, 100.0 * tot_acc / tot_off))
    print("  prompt read: fresh %d tok in %.1f s -> %.1f tok/s; reused %d" % (tot_read, tot_read_ms / 1000.0, tot_read / (tot_read_ms / 1000.0) if tot_read_ms else 0, tot_reused))
    # per-request weighted stats distribution
    tps = [r["tps"] for r in rs if r["gen"] >= 64]
    print("  tps (gen>=64): median %.1f  min %.1f max %.1f" % (statistics.median(tps), min(tps), max(tps)))
    # split by context band
    for lo, hi in ((0, 16000), (16000, 32000), (32000, 64000), (64000, 96000), (96000, 200000)):
        b = [r for r in rs if lo <= r["pt"] < hi and r["gen"] >= 64]
        if b:
            tg = sum(r["gen"] for r in b); tm = sum(r["gen_ms"] for r in b); ta = sum(r["acc"] for r in b); to = sum(r["off"] for r in b)
            print("   ctx %6d-%6d: n=%2d genTps=%.1f acc=%.1f%%" % (lo, hi, len(b), tg / (tm / 1000.0), 100.0 * ta / to))

# requests between 04:25 and 07:14?
mid = [l for l in lines if re.match(r"12-21 0[4-7]:", l) and "generated in" in l and not re.match(r"12-21 07:(1[4-9]|2[0-9]|3[0-2])", l)]
print("\nrequests between 04:00 and 07:14:", len(mid))
for l in mid[:10]: print("  ", l[:220])
print("all generated lines in 04-07 hour range:", sum(1 for l in lines if re.match(r"12-21 0[4-7]:", l) and "generated in" in l))
