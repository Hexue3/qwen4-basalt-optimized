"""Engine-agnostic streaming benchmark: TTFT / prefill / decode from the wire only.

Why: bench-long.py reads `local_metrics` (our engine's extension). seppia only speaks plain
OpenAI streaming, so the same A/B needs a client that measures the response itself:
  ttft      = first non-empty delta.content or delta.reasoning_content
  decode    = (completion_tokens - 1) / (wall - ttft)
  prefill   = prompt_tokens / ttft            (upper bound: TTFT also carries HTTP/template)
Usage:
  python bench-api.py --label x --tokens 42000 --n 6 --discard 2 [--temp 0 --seed 42]
"""
import argparse
import json
import os
import random
import statistics
import time
import urllib.request

URL = os.environ.get("QWEN4_API", "http://127.0.0.1:8051/v1/chat/completions")
MODEL = os.environ.get("QWEN4_MODEL", "Qwen4-35B-A3B")
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))

FILLER = (
    "本地大模型推理会同时用到 GPU 显存、系统内存、CPU 计算和磁盘 IO。"
    "MoE 模型每个 token 只激活部分专家，未激活的专家权重可以放在内存或磁盘；"
    "上下文长度决定 KV cache 的大小；投机解码用草稿模型一次验证多个 token。"
    "下面是一段工程背景资料，请记住它，后面会提问。\n"
)
QUESTION = ("以上资料里提到影响推理速度的因素有哪些？请用 200 字以内总结，"
            "然后写一个 Python 函数统计字符串里每个字符出现的次数。")


def build_prompt(tokens, nonce=None):
    # bench-long.py's calibration: --tokens 42000 lands near 73.7K real tokens
    target = int(tokens * 3.2)
    parts, total, i = [], 0, 0
    while total < target:
        block = f"[段落 {i}] " + FILLER
        parts.append(block)
        total += len(block)
        i += 1
    head = f"[run {nonce}]\n" if nonce else ""
    return head + "".join(parts) + "\n\n" + QUESTION


def stream_once(prompt, max_tokens, effort, temp, seed):
    body = {"model": MODEL, "messages": [{"role": "user", "content": prompt}],
            "max_tokens": max_tokens, "stream": True,
            "stream_options": {"include_usage": True}}
    if effort:
        body["reasoning_effort"] = effort
    if temp is not None:
        body["temperature"] = temp
    if seed is not None:
        body["seed"] = seed
    req = urllib.request.Request(URL, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    t0 = time.perf_counter()
    ttft = None
    usage = {}
    chunks = 0
    with OPENER.open(req, timeout=3600) as resp:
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
    ct = usage.get("completion_tokens")
    pt = usage.get("prompt_tokens")
    if ct is None:
        ct = 0
    decode = (ct - 1) / max(1e-6, wall - (ttft or 0)) if ct > 1 and ttft else 0.0
    prefill = (pt / ttft) if pt and ttft else 0.0
    return {"ttft_s": round(ttft or 0, 3), "wall_s": round(wall, 2),
            "prompt_tokens": pt, "completion_tokens": ct, "chunks": chunks,
            "prefill_tps": round(prefill, 1), "decode_tps": round(decode, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--label", required=True)
    ap.add_argument("--tokens", type=int, default=42000)
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--discard", type=int, default=0)
    ap.add_argument("--max-tokens", type=int, default=256)
    ap.add_argument("--effort", default="low")
    ap.add_argument("--temp", type=float, default=0.0)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--nonce", action="store_true",
                    help="new prompt prefix per request so the prefix cache always misses "
                         "(cold prefill); off = cache-warm steady-state decode")
    a = ap.parse_args()

    prompt = build_prompt(a.tokens)
    print(f"filler chars: {len(prompt)}  api={URL}  nonce={a.nonce}", flush=True)
    def p(): 
        return build_prompt(a.tokens, f"{random.getrandbits(48):012x}") if a.nonce else prompt
    print("warm-up ...", flush=True)
    w = stream_once(p(), 16, a.effort, a.temp, a.seed)
    print("warm:", json.dumps(w), flush=True)
    for i in range(a.discard):
        d = stream_once(p(), a.max_tokens, a.effort, a.temp, a.seed)
        print(f"discard {i+1}: {d['decode_tps']} tok/s", flush=True)

    rows = []
    for i in range(a.n):
        r = stream_once(p(), a.max_tokens, a.effort, a.temp, a.seed)
        rows.append(r)
        print(json.dumps(r), flush=True)

    dec = sorted(r["decode_tps"] for r in rows)
    pre = sorted(r["prefill_tps"] for r in rows)
    med = statistics.median
    print(f"median decode tps @ {a.label}: {med(dec):.1f}  (min {dec[0]:.1f} / max {dec[-1]:.1f})")
    print(f"median prefill tps @ {a.label}: {med(pre):.1f}")
    print(f"prompt_tokens={rows[0]['prompt_tokens']}  out_tokens={rows[0]['completion_tokens']}")


if __name__ == "__main__":
    main()
