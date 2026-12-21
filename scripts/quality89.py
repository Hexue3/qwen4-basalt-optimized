"""89-question mixed quality baseline (GSM8K 24 + MMLU-Pro 24 + CMMLU 24 + HumanEval 17).

Why: the 6-probe `quality.py` is too coarse to price the lossy tuning knobs (tail-skip,
cache-bias, window, snap-dtype). engine-tuning-kit's advice was to grade against a mixed
benchmark instead. Datasets are pinned locally in quality89/data (fetched from hf-mirror,
which is reachable here while huggingface.co and raw.githubusercontent.com are not).

Grading is deliberately mechanical: numeric match for GSM8K, option letter for MMLU-Pro /
CMMLU, and the benchmark's own unit tests for HumanEval (executed in a subprocess).

Usage:
  python quality89.py --label prod                 # full 89
  python quality89.py --label quick --limit 8      # smoke test
  python quality89.py --label nothink --effort off # thinking off
"""
import argparse
import csv
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT / "_deps"))
import pyarrow.parquet as pq  # noqa: E402

DATA = ROOT / "quality89" / "data"
RESULTS = ROOT / "results"
RESULTS.mkdir(exist_ok=True)
URL = os.environ.get("QWEN4_API", "http://127.0.0.1:8051/v1/chat/completions")
MODEL = os.environ.get("QWEN4_MODEL", "Qwen4-35B-A3B")
# HumanEval's unit tests run here: the engine package ships its own python.
RUNNER_PY = os.environ.get("QWEN4_PY", r"D:\Qwen4\Qwen4-35B-A3B-Heretic-v3-Q4_K_Pure-Win64\python\python.exe")
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

N_GSM8K, N_MMLUPRO, N_CMMLU, N_HUMANEVAL = 24, 24, 24, 17
# Six subjects x 4 questions = 24, all verified present in cmmlu_v1_0_1.zip/test.
CMMLU_SUBJECTS = ["astronomy", "computer_science", "elementary_mathematics",
                  "high_school_biology", "chinese_history", "economics"]


def ask(prompt, max_tokens, effort, temperature=0.0, seed=42):
    body = {
        "model": MODEL,
        "messages": [{"role": "user", "content": prompt}],
        "temperature": temperature,
        "seed": seed,
        "max_tokens": max_tokens,
        "reasoning_effort": effort,
        "stream": False,
    }
    req = urllib.request.Request(URL, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    with OPENER.open(req, timeout=3600) as resp:
        data = json.loads(resp.read())
    m = data.get("local_metrics") or {}
    u = data.get("usage") or {}
    return {
        "text": (data["choices"][0]["message"].get("content") or "").strip(),
        "secs": round(time.perf_counter() - t0, 2),
        "tokens": u.get("completion_tokens"),
        "tps": round(m.get("decode_tps") or 0, 1),
    }


# ---------------------------------------------------------------- loaders
def load_gsm8k():
    t = pq.read_table(DATA / "gsm8k-test.parquet").to_pylist()
    out = []
    for i, r in enumerate(t[:N_GSM8K]):
        gold = r["answer"].split("####")[-1].strip()
        out.append({"id": f"gsm8k-{i}", "cat": "gsm8k", "gold": gold,
                    "prompt": ("Solve the problem. Give the reasoning, then write the final "
                               "number alone on the last line.\n\n" + r["question"]),
                    "max_tokens": 1536})
    return out


def load_mmlupro():
    t = pq.read_table(DATA / "mmlupro-test.parquet").to_pylist()
    out = []
    for i, r in enumerate(t[:N_MMLUPRO]):
        opts = list(r["options"])
        letters = "ABCDEFGHIJ"[:len(opts)]
        body = "\n".join(f"{letters[j]}. {o}" for j, o in enumerate(opts))
        out.append({"id": f"mmlupro-{r['question_id']}", "cat": "mmlupro",
                    "gold": str(r["answer"]).strip().upper()[:1],
                    "prompt": (f"Answer the multiple-choice question. Reply with the single "
                               f"letter of the correct option.\n\n{r['question']}\n{body}"),
                    "max_tokens": 640})
    return out


def load_cmmlu():
    z = zipfile.ZipFile(DATA / "cmmlu.zip")
    names = [n for n in z.namelist() if n.startswith("test/") and n.endswith(".csv")]
    per = max(1, N_CMMLU // len(CMMLU_SUBJECTS))
    out = []
    for subject in CMMLU_SUBJECTS:
        match = [n for n in names if subject in n]
        if not match:
            continue
        with z.open(match[0]) as f:
            rows = list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8")))
        for r in rows[:per]:
            body = "\n".join(f"{k}. {r[k]}" for k in ("A", "B", "C", "D"))
            out.append({"id": f"cmmlu-{subject}-{len(out)}", "cat": "cmmlu",
                        "gold": str(r["Answer"]).strip().upper()[:1],
                        "prompt": ("鍥炵瓟涓嬮潰杩欓亾涓枃鍗曢€夐锛屽彧鍥炲姝ｇ‘閫夐」鐨勫瓧姣嶃€俓n\n"
                                   f"{r['Question']}\n{body}"),
                        "max_tokens": 640})
    return out[:N_CMMLU]


def load_humaneval():
    t = pq.read_table(DATA / "humaneval-test.parquet").to_pylist()
    out = []
    for r in t[:N_HUMANEVAL]:
        out.append({"id": r["task_id"], "cat": "humaneval", "gold": r["entry_point"],
                    "prompt": (r["prompt"] + "\n\nFinish the function above. Reply with the "
                               "complete Python code only, no explanation and no test code."),
                    "max_tokens": 1536, "test": r["test"], "entry_point": r["entry_point"]})
    return out


# ---------------------------------------------------------------- graders
NUM_RE = re.compile(r"-?\d[\d,]*\.?\d*")


def grade_number(text, gold):
    gold_n = gold.replace(",", "").replace("$", "").strip()
    preds = [m.group(0).replace(",", "") for m in NUM_RE.finditer(text)]
    if not preds:
        return False, "no_number"
    last = preds[-1]
    try:
        if abs(float(last) - float(gold_n)) < 1e-6:
            return True, "ok"
    except ValueError:
        pass
    if last == gold_n:
        return True, "ok"
    return False, f"last={last} gold={gold_n}"


def grade_letter(text, gold, letters):
    """Take the letter the model settles on: an explicit answer phrase first, else the last
    standalone option letter."""
    up = text.upper()
    m = re.findall(r"(?:绛旀|ANSWER|OPTION|閫夐」)\s*(?:鏄瘄涓簗:|\s)*[\(\[]?([A-J])\b", up)
    if m:
        pick = m[-1]
    else:
        cands = re.findall(r"(?<![A-Z0-9])([A-J])(?![A-Z0-9])", up)
        cands = [c for c in cands if c in letters]
        if not cands:
            return False, "no_letter"
        pick = cands[-1]
    return (pick == gold), f"pick={pick} gold={gold}"


def extract_code(text):
    blocks = re.findall(r"```(?:python)?\s*\n([\s\S]*?)```", text)
    code = "\n\n".join(blocks) if blocks else text
    return code.strip()


def grade_code(row):
    code = extract_code(row["text"])
    if not code:
        return False, "no_code"
    prog = code + "\n\n" + row["test"] + f"\n\ncheck({row['entry_point']})\n"
    with tempfile.TemporaryDirectory() as td:
        path = Path(td) / "cand.py"
        path.write_text(prog, encoding="utf-8")
        try:
            r = subprocess.run([RUNNER_PY, str(path)], capture_output=True, text=True,
                               timeout=25, encoding="utf-8", errors="replace")
        except subprocess.TimeoutExpired:
            return False, "timeout"
    if r.returncode == 0:
        return True, "ok"
    tail = (r.stderr or "").strip().splitlines()
    return False, (tail[-1][:90] if tail else "failed")


def grade(row):
    cat = row["cat"]
    if cat == "gsm8k":
        return grade_number(row["text"], row["gold"])
    if cat == "mmlupro":
        return grade_letter(row["text"], row["gold"], "ABCDEFGHIJ")
    if cat == "cmmlu":
        return grade_letter(row["text"], row["gold"], "ABCD")
    return grade_code(row)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--effort", default="low")
    ap.add_argument("--limit", type=int, default=0, help="cap the number of questions")
    ap.add_argument("--cats", default="", help="comma list: gsm8k,mmlupro,cmmlu,humaneval")
    ap.add_argument("--ref", default=None, help="earlier quality89 json to diff against")
    a = ap.parse_args()

    rows = load_gsm8k() + load_mmlupro() + load_cmmlu() + load_humaneval()
    if a.cats:
        want = {s.strip() for s in a.cats.split(",")}
        rows = [r for r in rows if r["cat"] in want]
    if a.limit:
        rows = rows[:a.limit]
    print(f"{len(rows)} questions, effort={a.effort}, api={URL}", flush=True)

    ref = {}
    if a.ref and Path(a.ref).is_file():
        ref = {r["id"]: r["ok"] for r in json.loads(Path(a.ref).read_text(encoding="utf-8"))["rows"]}
        print(f"reference: {a.ref}", flush=True)

    out, passed = [], 0
    by_cat = {}
    t0 = time.time()
    for i, row in enumerate(rows, 1):
        res = ask(row["prompt"], row["max_tokens"], a.effort)
        ok, detail = grade({**row, "text": res["text"]})
        passed += int(ok)
        by_cat.setdefault(row["cat"], [0, 0])
        by_cat[row["cat"]][0] += int(ok)
        by_cat[row["cat"]][1] += 1
        flip = "" if row["id"] not in ref else (" +" if ok and not ref[row["id"]]
                                               else (" -" if ref[row["id"]] and not ok else " ="))
        out.append({"id": row["id"], "cat": row["cat"], "ok": ok, "detail": detail,
                    "gold": row["gold"], "text": res["text"], "tps": res["tps"],
                    "tokens": res["tokens"], "secs": res["secs"]})
        print(f"[{i}/{len(rows)}] {'PASS' if ok else 'FAIL'} {row['id']:<22}{flip} "
              f"{res['tokens']}tok {res['tps']}tps {detail}", flush=True)

    total = len(rows)
    summary = {"label": a.label, "effort": a.effort, "api": URL,
               "score": f"{passed}/{total}", "pct": round(100.0 * passed / total, 1),
               "by_cat": {k: f"{v[0]}/{v[1]}" for k, v in by_cat.items()},
               "elapsed_s": round(time.time() - t0, 1), "rows": out}
    path = RESULTS / f"quality89-{a.label}.json"
    path.write_text(json.dumps(summary, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"\nscore {passed}/{total} ({summary['pct']}%)  {summary['by_cat']}")
    print(f"-> {path}")


if __name__ == "__main__":
    main()

