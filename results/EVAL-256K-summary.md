# 256K 全量评测表（2026-12-20）

## 口径

- **上下文**：256K（262144）
- **测速**：`qwen4-bench\bench-api.py` 流式 API 计时（引擎无关）
  - short：306-token prompt，n=6，discard 1，max_tokens 256，temp 0，seed 42
  - 74K：73727-token prompt，n=8，discard 4，max_tokens 256，temp 0，seed 42
  - 冷 prefill：`--nonce`（每请求新前缀，强制未命中缓存）测 TTFT → prompt_tokens / ttft
- **稳定性**：每个候选重复 3 轮（每轮独立 bench-api 调用），报轮间中位数的 range / median（%）与单轮内 min–max
- **智力**：`quality89.py` — GSM8K 24 + MMLU-Pro 24 + CMMLU 24 + HumanEval 17 = 89 题；temp 0、seed 42、effort low；HumanEval 真执行单测
- **硬件**：RTX 5060 Ti 8GB + i5-14600K + 32GB DDR4；Windows；生产停、单卡独占

## 主表（256K）

| 候选 | 配置要点 | short 中位（3 轮）| 74K 中位（3 轮）| 74K 冷 prefill | 智力 89 题 |
|---|---|---:|---:|---:|---:|
| 生产 Q4_K_Pure（PolyStrata）| qwen4-sm89.exe 0.1.66；Q4_K_Pure；basinkv wht_int4 + tail-skip 5 + defer-rank 4 + cache-bias .5 + snap fp16 + df2 + window 4 + threads 6 | 94.1 | 86.0 | 1100 tok/s（66.9s）| 81/89（91.0%）|
| GSQ v2（PolyStrata）| Heretic-v3 GSQ-RCO IQ3_XXS；basinkv wht_int4 + cache-bias .5/from2 + df2 + window 4 + vram-reserve 384 + basinkv-resident 1024 + threads 6；ctx 262144 | 108.3 | **117.2** | 853（86.1s）| 82/89（92.1%）|
| **basalt e2（NVFP4）** | basalt 0.10.0；Qwen4-35B-A3B-NVFP4.basalt 32.02GiB；kv nvfp4 + spec 6 + reserve 256 + adapt-every 2 / swaps 32 / decay .98 + drafter mtp + pool 11；ctx 262144 | **116.8** | 109.0 | **4071**（18.1s）| **83/89（93.3%）** |
| Strata + Heretic custom | Niko Strata 0.2.35（q4_lite 0.1.84）；Heretic-v3 GSQ-RCO IQ3_XXS（custom build）；spec 4 + reserve 256 + ram-keep-gib 5；ctx 256K | 95.0 | 90.5 | 1930（38.3s）| **83/89（93.3%）** |
| Strata + abliterated | 同上引擎；SC117 GSQ-RCO-IQ3_XXS-abliterated + Q8_0 PLE；spec 4 + reserve 256 + ram-keep-gib 5；ctx 256K | 92.5 | 91.7 | 1926（38.2s）| 81/89（91.0%）* |

\* abliterated 前一次 89 题 = 83/89（23/19/24/17）；同配置重跑 81/89（23/18/23/17）→ 质量题有 ±2–3 题噪声。

## 稳定性明细（3 轮）

| 候选 | short 三轮（中位）| short 轮间极差 | 74K 三轮（中位）| 74K 轮间极差 | 单轮内 min–max（short / 74K）|
|---|---|---:|---|---:|---|
| 生产 Q4_K_Pure | 92.9 / 94.1 / 100.1 | 7.7% | 86.0 / 80.3 / 86.5 | 7.2% | 88.7–101.5 / 77.6–99.5 |
| GSQ v2 | 108.3 / 103.8 / 111.7 | 7.3% | 117.2 / 113.3 / 122.2 | 7.6% | 98.3–117.0 / 98.6–128.4 |
| basalt e2 | 118.3 / 113.8 / 116.8 | 3.9% | 105.2 / 109.8 / 109.0 | 4.2% | 106.4–125.9 / 98.3–113.6 |
| Strata Heretic | 92.2 / 95.0 / 95.3 | 3.3% | 91.8 / 90.5 / 90.2 | 1.8% | 90.4–99.1 / 87.1–94.8 |
| Strata abliterated | 92.5 / 92.8 / 92.4 | 0.4% | 90.8 / 92.8 / 91.7 | 2.2% | 87.0–99.3 / 85.4–97.9 |

## 智力细项（89 题，256K）

| 候选 | GSM8K /24 | MMLU-Pro /24 | CMMLU /24 | HumanEval /17 | 总分 |
|---|---:|---:|---:|---:|---:|
| 生产 Q4_K_Pure | 23 | 19 | 22 | 17 | 81（91.0%）|
| GSQ v2 | 23 | 18 | 24 | 17 | 82（92.1%）|
| basalt e2 | 24 | 19 | 23 | 17 | 83（93.3%）|
| Strata Heretic | 23 | 19 | 24 | 17 | 83（93.3%）|
| Strata abliterated（两次）| 23 | 19→18 | 24→23 | 17 | 83 / 81（91.0–93.3%）|

- 五个候选智力都在 **81–83/89** 一档，差异在噪声内（同配置重跑 ±2–3 题；生产 200K 时 84/89 → 256K 81/89）。
- HumanEval 全部 17/17；GSM8K 23–24；MMLU-Pro 18–19；CMMLU 22–24。

## 附：其它上下文/口径的历史数据（不可与上表混比）

- 200K：生产 74K decode 91.4（bench-long.py，不同 harness）；GSQ v2 200K：short ~108–119 / 74K 126–129（bench.py/bench-long.py 口径）。
- 128K：Strata 官方 UD-IQ4_XS 全 env+spec6 = short 49.0 / 74K 48.0 / prefill 1145；basalt 基线（未调参）= 90.4 / 77.6 / 2894；Strata Heretic 默认 60。
- 128K 调参后：basalt e2 = 124.2/125.8 short，117.3/115.7 74K（ABAB 两次）。
- UD-IQ4_XS @256K：arena 需 21.25+5 GiB 而可用 17.6 → 回退 mmap，26.6/26.0 tok/s（已按用户要求删除该模型）。
