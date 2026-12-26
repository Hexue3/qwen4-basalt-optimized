# 优化记录 · Qwen4-35B-A3B Basalt（2026-12-20 晚 → 12-21）

硬件：RTX 5060 Ti 8GB（sm_120）、i5-14600K（6P+8E，20 逻辑核）、32GB DDR4-3200。
模型：Qwen4-35B-A3B NVFP4 pack（34.38GB），一开始是 Heretic-v3 abliterated，后来换成 Swift-Heretic（见下）。
基准：short = bench-api `--tokens 100 --n 6` 的 decode 中位；long = `--tokens 42000`（73727 token prompt）`--n 8` 的 decode 中位；质量 = 自建 quality89（GSM8K 24 + MMLU-Pro 24 + CMMLU 24 + HumanEval 17，effort low 除非标注）。

## 最终生产（推荐）

`basalt_config.swift-rt6.json`
- model = Swift-Qwen4-35B-A3B-Heretic.basalt
- drafter dflash2，spec 6，suffix-draft 6，kv nvfp4，ctx 262144，vram-reserve 256，checkpoint-pool 512，ram-reserve 1024，resident-experts，adapt-every 2 / adapt-swaps 16 / decay 0.98
- pool-workers 0 + pool-affinity p-cores（→ 5 worker），route-tail-skip 6
- vision: cpu；conversation-cache-disk 16384 MiB / queue 6144 / dir C:\\Qwen4-Basalt\\conv-cache / idle 180s
- exe = gu8（self-v0.10.0-gu8.exe）
- 实测：short ~176→184 t/s，74K long ~143–145 t/s，CPU ~5.5/5.8 核；质量 low 84/89（xhigh 81）

上一代（旧 Heretic-v3 + rt6）: short 167.3 / long 142.3，质量 82/89 (low)，80/89 (xhigh)。

## 主要收益（按贡献）

### 1. route-tail-skip（borrowed from PolyStrata「tail-skip」）

`--route-tail-skip R`：decode 窗口里，GPU 没驻留的专家，若窗口内所有 entry 都把它排在 R 或更低（0-based of k，Qwen4 k=10）→ 不拷贝不计算、权重 0。
- off（旧 Heretic）：short 132.4 / long 123.7，质量 low —（xhigh 81）
- rt7：151.4 / 129.9，质量 low 84、xhigh 78
- rt6：167.3 / 142.3，质量 low 82、xhigh 80
- rt5（试过）：174.5 / 150.4（+37%），质量 low 81（掉 3）
- `route-prior 0.5`（类似 PolyStrata cache-bias）：只 long +9.5%，和 rt 叠加无额外收益
→ 选 rt6（速度甜点、质量 −2）。

### 2. DFlash2 drafter

原配置用 mtp；改 dflash2（p-cores 配置下 ABBA）：MTP 125.5/110.1 → DFlash2 127.35/118.55 → 短 +1.5%、long +7.7%。
DFlash2 多占 0.4GiB（cuda0 5.5 vs 5.9），hit 70 vs 72，但净 tps 更高。
- 试过 incoai 的 long-context DFlash2 微调（790MB，convert `--splice --drafter` 重打新 pack 34.25GB）：ABBA 无收益（旧 161.1/141.1 vs 新 162.0/142.8），已删。
- dmtp 需要 pack 的 meta.dmtp 段（没有），用不了。

### 3. pool-affinity p-cores + pool-workers 0

- 之前 pool-workers 11：decode ~11–14 核 / 20 逻辑核
- `pool-affinity: p-cores`（P 核 6 个 − host 1 = 5 worker）：5.65 / 5.24 核，速度 127.1/109.7 vs 11 worker 129.7/112.3 → −2% 换 CPU −50%
- OS ProcessorAffinity 硬绑 P 核（mask 0xFFF）+ pool 11：CPU 不降（11 核），long −3.5% → 不好
- 其它 worker 数（3/4/5/6/7/8/10/12/13/14）也扫过；6 与 p-cores 差不多但 CPU 略多。

### 4. suffix-draft 3 → 6

prompt-lookup 草稿阈值。rt6 下：base 159.25/139.0 → suffix6 167.1/146.2（+4.9%/+5.2%）。
无损（草稿都被严格验证）。spec10 无效。

### 5. gu8 算子融合（自编译）

- 14600K CPUID：AVX2=1 BMI2=1 AVX-VNNI=1 AVX-VNNI-INT8=0 AVX512=0 → NVFP4 CPU 内核走 `nvfp4_avx2_dpbusd`（vpdpbusd）。
- `nvfp4_avx2_rows.inc` 的 `kFusedGuTokens` 原为 `AVX-VNNI-INT8 ? 8 : 2`；我们把普通 AVX-VNNI 也设为 8 → 8-token 窗口的 gate/up 共享激活融合（rows_dot<2,NT>）。
- ABBA: base 127.0/117.5 → gu8 130.6/119.7（+2.8%/+1.9%）；2×2 中 +0~2.5%。质量 84/89（同基线）。
- exe = self-v0.10.0-gu8.exe（sha16 008131351B88BD3F）。

### 6. 失败/回退的尝试（重要教训）

- **adapt-decay 1.0**：固定重复 prompt 的 bench +7~8%，但真实换话题后 hit 从 70→61，速度 −14%（新龙园林）。改用回 0.98（换话题很快恢复）。
- **pool-workers 6**：省 CPU 但 −1~4%；配合 p-cores 后用 p-cores。
- **DFlash2 vs MTP**：早期 baseline 下 dflash2 慢（79.5），e2 配置下才反超 → 固定结论要看同配置。
- **kv-resident 20480**（262K 下）：−6~10%；**route-tail-skip 9**：无收益；mtp-window 8k/16k、spec4/5/7/8/10/12、adapt-swaps 48、suffix4、prefill-cpu-share .2/.4/.8、显式 --prefill chunk：无效/更差。
- **basalt main（295 commits 之后）**：ABBA 无收益（123.5/111.2 vs 125.3/110.0 量级）。
- **PR #2322（WDDM solo DFlash2 captured batch graph）**：ABBA 均值 159.55/134.35 vs 158.95/132.1 → +0.4%/+1.7%，噪声内，未采用（exe 在 engine-variants）。
- **reasoning effort high/xhigh**：89 题反而 −2~3 分（低 effort 最好）。
- **KV 精度** nvfp4→int8：KLD +0.0063、top1 −0.23pt（很小），但 int8 KV 大一倍，会挤专家缓存 → 不换。MXFP8 pack 需要 96GB 卡。

## 模型替换：Swift-Heretic

- Swift-Qwen4-35B-A3B 是 ukisai 的 reasoning-efficient 微调（宣称 thinking token −54%、Terminal-Bench +7pp）。
- 我们用 `johnlockejrr/Swift-Qwen4-35B-A3B-Heretic-Basalt`（Swift + Heretic 无审查，34.38GB，sha256 3189ad10…1812b）。
- 同配置 ABBA：速度持平（Swift 148.3/145.7 vs 旧 155.2/141.8）；89 题 low 84 vs 82、token 11236 vs 12501（−10%）、elapsed 131.7 vs 137.5s。
- 诚实说：84 vs 82 也在 ±2 噪声内；但 token 更少是实打实。

## 质量矩阵（quality89，/89）

| 模型 | rt6 low/xhigh | rt7 low/xhigh | off low/xhigh |
|---|---|---:|---:|
| Heretic-v3（旧） | 82 / 80 | 84 / 78 | — / 81 |
| Swift-Heretic | 84 / 81 | 82 / 80 | 82 / 82 |

## 其它环境经验

- 显存被 Edge（447MB）等占用 → `expert cache auto … -> 1936 slots`（正常 2036）→ hit 71→64 → tps 117→94；关 Edge 重启后恢复，甚至到 138.9/129.8。
- 用 `--decode-timing --wait-stats` 可看窗口内 host/GPU 拆分（曾量到 27ms 窗口里 11.3ms 等 CPU 池）。
- 改 CPU 侧：pool-workers 就是 CPU 专家池线程数；`pool-affinity p-cores` 按 P 核数定。
- 日志：engine log 在 `C:\Users\hhh\.cache\basalt\<hash>\engine.log`（本机 2b6e2668d86e1b56）。
- 完整历史（含每次数字）见原机 memory §2.41–2.54；本文件是摘要。


## 2026-12-21 16:45 更新

- **磁盘会话缓存**（conversation-cache-disk-mib 16384 / queue 6144 / dir C:\\Qwen4-Basalt\\conv-cache / idle 180s）：实测 105,283 tokens 从盘读回 241.5 ms（0.94 GB state），整段恢复 424.9 ms；空闲 181 s 的 111,054 token 会话离开 VRAM。只用于停放→水合，不做每 token 磁盘分页。
- **adapt-swaps 16**（32→16）：短测 4 次一致 +4.9%（~184.9 vs 176.2），long −1.3%（143.5 vs 145.4）→ 采用。adapt-every 1 / adapt-swaps 64 / ple-row-cache 2M / ple-inflight 512 均无收益。
- **vision: cpu**：默认 vision off（images:false）→ 设 models[0].vision=cpu → images:true；1x1 红色 PNG 4.9s 回答「红色」。
- **DSH**：qwen4turbo 的 contextWindow 需同步（256K=262144）；DSH 的 contextWindow 只是声明预算，硬上限在引擎 max-context（当前 262144）。DSH 默认 reasoningEffort 仍 xhigh（建议 low/high，未改）。
- 最终配置：basalt_config.swift-rt6-256k-convdisk-as16.json。


## 2026-12-26 升级 basalt v0.11.0（v1.2.0）

- 上游 v0.11.0（12-23）源码 sm_120 编译（CUDA 13.0.2 / MSVC 14.44 / BASALT_MODELS=qwen4exp / CMAKE_CUDA_ARCHITECTURES=120）；build 脚本 `scripts\build_basalt_v011_gu8.bat`。
- 保留：gu8（`nvfp4_avx2_rows.inc` kFusedGuTokens = BASALT_NVFP4_VNNI_INT8 ? 8 : (BASALT_NVFP4_VNNI ? 8 : 2)）；solo.cpp PR#2322 已在上游（destroy_batch_graphs，无需再打）。
- 新增 phys-memory（4 处 `hm = hm.physical()`）：v0.11 的 Windows 新逻辑 available=min(物理, commit)，本机 commit 15.6 < 物理 20.5 GiB → auto ram-experts 17.0→11.1GB（2.5GB 专家掉 SSD，短 −10%）；修后 placed ram 14.6GiB / loaded 20.2GiB 与 v0.10 一致（resident_plan.cpp / resident_load.cpp / cache_size.cpp / core/expert_source_complement.cpp read_host_memory）。
- ABBA：短 197.8/198.9 vs v0.10 167.2/167.4（+18%）；74K 160.6/159.6 vs 154.2/145.0（+7~10%）；quality89 low 83/89（旧 84 同档）。
- exe sha256 70C96F11483DB436DB644DCD527BC58A6B0930CA7EB60480D8DA9F1D936332EB（233,692,160 B）；旧 exe 仍留 engine-variants\self-v0.10.0-gu8.exe 可回退（switch_basalt.py rollback）。
