# Qwen4-35B-A3B · Basalt 8GB 优化包（不含模型）

> **⬇️ 完整包（含引擎二进制）在这里**：https://github.com/Hexue3/qwen4-basalt-optimized/releases/tag/v1.2.0 → `basalt-optimized-share.zip`（1.07GB，1,068,473,128 B，sha256 `1bdad117…37a8`）
> 解压后 `engine\bin\basalt.exe` 就是 **basalt v0.11.0 + gu8 + phys-memory 自编译优化版**（sha256 前16 `70C96F11483DB436`，`--version` = v0.11.0）；`engine-variants\` 里 6 个 exe（官方 v0.10.0 / 自编译 v0.10 base / v0.10 gu8 / v0.10 gu8-pr2322 / main / **v0.11.0-gu8-phys**）。**Git 仓库本身只放文本与源码**（GitHub 单文件 100MB 限制，exe 在 Release zip 里）。
>
> 更新时间：2026-12-26 14:00（最新版：basalt v0.11.0 升级）
> 调参针对：**RTX 5060 Ti 8GB / i5-14600K（6P+8E）/ 32GB DDR4**。自编译 exe 只编了 **sm_120（RTX 50 系 Blackwell）**。

## 2026-12-26 更新：basalt v0.11.0 → v0.11.0-gu8-phys（v1.2.0）

- 上游 **v0.11.0**（2026-12-23）编译 sm_120；**保留** v0.10 的本地优化 gu8（`kFusedGuTokens`，VNNI 分支也=8）；v0.10 的 solo.cpp PR#2322 上游已自带（`destroy_batch_graphs`）。
- **新增 phys-memory 补丁 ×4**：v0.11 在 Windows 把 available 取 min(物理, commit)；本机系统托管页面文件下 commit 只有 15.6 GiB < 物理 20.5 GiB → 自动 RAM 专家 17.0→11.1 GB（2.5GB 专家落 SSD，短请求 −10%）。在 `qwen4exp/load` 的 `resident_plan.cpp`、`resident_load.cpp`、`cache_size.cpp` 和 `core/expert_source_complement.cpp` 的 `read_host_memory()` 各加 `hm = hm.physical()` → 恢复 v0.10 的物理口径，placed ram 14.6GiB / loaded 20.2GiB。
- **ABBA 实测**（short n=5，long n=3，交错）：**短 197.8 / 198.9**（v0.10-gu8 167.2 / 167.4 → **+18%**）；**74K 长 160.6 / 159.6**（v0.10 154.2 / 145.0 → **+7~10%**）；**quality89 low 83/89**（gsm8k 24/24、mmlupro 19/24、cmmlu 23/24、humaneval 17/17，旧 84/89 同档）。
- 新 exe sha256 `70C96F11483DB436DB644DCD527BC58A6B0930CA7EB60480D8DA9F1D936332EB`（233,692,160 B）。
- 回退：`engine-variants\self-v0.10.0-gu8.exe`（sha 00813135…）即上一版；`scripts\switch_basalt.py rollback` 一键换回。
- 全部数据 `docs/UPGRADE-2026-12-26.md`，源码改动补丁 `docs/basalt-v0.11.0-gu8-phys.patch`，结果 `results/basalt-ab-v011-*.json`、`results/quality89-v011-phys2-89.json`。

## 当前生产配置（最终）

`basalt_config.swift-rt6-256k-convdisk-as16.json`（另存为 `basalt_config.json`）：
- 模型 **Swift-Heretic**（`models[0].model`，见下）
- `max-context: 262144`（256K；KV 全在 VRAM，无 kv-resident）
- drafter dflash2、spec 6、suffix-draft 6、route-tail-skip 6、adapt-every 2、**adapt-swaps 16**、adapt-decay 0.98
- pool-workers 0 + pool-affinity p-cores（5 worker）、vram-reserve 256、checkpoint-pool 512、ram-reserve 1024、resident-experts
- **vision: cpu**（images=true；CPU 视觉编码，慢）
- **磁盘会话缓存**：`conversation-cache-disk-mib: 16384`、`conversation-cache-disk-queue-mib: 6144`、`conversation-cache-dir: C:\Qwen4-Basalt\conv-cache`、`conversation-idle-seconds: 180`

实测（v0.11.0-gu8-phys）：**short ~198 / 74K long ~160 t/s**；v1.1.0（v0.10-gu8）：short ~176–186 / 74K long ~143–146 t/s，CPU ~5.5/5.8 核，hit 74–80%；74K 命中缓存 TTFT 0.05–0.06 s。

## 目录

```
engine/                 官方 basalt v0.10.0 Windows 发布包（.venv / serve / data / docs / bin ...）
                        engine\bin\basalt.exe = 自编译 v0.11.0-gu8-phys 优化版（sha256 前16: 70C96F11483DB436）
                        带 CUDA 13 运行库 dll
engine-variants/        6 个 exe：
  official-v0.10.0.exe        上游官方原版
  self-v0.10.0-base.exe       自编译基线（无 gu8）
  self-v0.10.0-gu8.exe        自编译 + gu8 算子融合（v1.1.0，= 上一版 engine\bin）
  self-v0.10.0-gu8-pr2322.exe 再加 PR#2322（WDDM solo DFlash2 graph；实测噪声内，未采用）
  self-main-20261221.exe      main 分支（比 v0.10.0 多 295 提交；无实测收益）
  self-v0.11.0-gu8-phys.exe   自编译 v0.11.0 + gu8 + phys-memory（= engine\bin\basalt.exe）
configs/                全部配置变体（注意：model 路径还是原机的 C:\Qwen4-Basalt\...，要改）
scripts/                调优 / bench / 切换脚本 + quality89 数据 + _deps（pyarrow）
source/basalt-0.10.0/   v0.10.0 源码副本（含 gu8 修改 + PR#2322 修改；无 bin）
                        v0.11.0 的 5 文件改动见 docs/basalt-v0.11.0-gu8-phys.patch（上游源: jesdga95/basalt @v0.11.0）
docs/                   flags 默认值、PR2322 diff 等
results/                89 题质量门结果 json
logs/                   ab-results.json、tune2-results.json、各次 bench 日志
specs/                  各实验的 arm 清单
```

## 怎么用（朋友）

1. **准备模型 pack**（本包不含，约 34GB）：
   - 我们用的：`johnlockejrr/Swift-Qwen4-35B-A3B-Heretic-Basalt` → `Swift-Qwen4-35B-A3B-Heretic.basalt`（34.38GB，sha256 `3189ad10…1812b`）
   - 旧模型：`SC117/Qwen4-35B-A3B-abliterated-Basalt` → `Qwen4-35B-A3B-abliterated-NVFP4.basalt`（sha256 `75c5399d…`）
   - 官方：`jesdga/Qwen4-35B-A3B-Basalt` → `Qwen4-35B-A3B-NVFP4.basalt`
2. **改配置里的模型路径**：
   ```
   powershell -ExecutionPolicy Bypass -File scripts\set_model_path.ps1 -Config configs\basalt_config.swift-rt6-256k-convdisk-as16.json -ModelPath D:\models\Swift-Qwen4-35B-A3B-Heretic.basalt -Out configs\my.json
   ```
3. **启动**（必须用 launcher；它自己会用 `.venv` 的 python）：
   ```
   engine\bin\basalt.exe serve --config configs\my.json
   ```
   接口 `http://127.0.0.1:8051/v1`；`/health` 有 `loaded/max_context/images`。
   ⚠ 不要用 uv 裸 python 跑 `-m serve.server`（缺 jinja2 等依赖）。
4. **推荐**：`basalt_config.swift-rt6-256k-convdisk-as16.json`（最终生产）。
   其它档：`swift-rt6.json`（无 convdisk/vision，质量 84/89 low，154/160）、`heretic-rt6-suffix6.json`（旧模型 167/142，质量 82）、`swift-rt7`/`heretic-rt7`（质量 84）。

## 配置速查表（RTX 5060 Ti 8GB 实测，256K 配置）

| 配置 | 模型 | rt | 质量 low / xhigh（89题） | short / 74K long (t/s) |
|---|---|---:|---:|---:|
| **swift-rt6-256k-convdisk-as16** ⭐当前 | Swift-Heretic | 6 | 84 / 81 | ~176→184 / 143–145 |
| swift-rt6 | Swift-Heretic | 6 | 84 / 81 | 154.4 / 160.2 |
| swift-rt7 | Swift-Heretic | 7 | 82 / 80 | 142.2 / 134.1 |
| swift-nort | Swift-Heretic | 关 | 82 / 82 | 139.6 / 124.8 |
| heretic-rt6-suffix6 | Heretic-v3（旧） | 6 | 82 / 80 | 167.3 / 142.3 |
| heretic-rt7 | Heretic-v3 | 7 | 84 / 78 | 151.4 / 129.9 |
| heretic-nort | Heretic-v3 | 关 | — / 81 | 132.4 / 123.7 |

xhigh 反而没有 low 高；route-tail-skip 6 → 7 → 关 速度逐级下降、质量略好。

## 优化点（相对官方 v0.10.0 默认）

- **gu8 算子融合**（自编译）：`src/kernels/cpu/nvfp4_avx2_rows.inc` 的 `kFusedGuTokens` 对 AVX-VNNI 路径从 2 放开到 8。+1~2%。
- **pool-affinity p-cores + pool-workers 0**：按 P 核数定 CPU 专家池（6 P − host = 5 worker），CPU ~11→5.5 核，速度 −2%。
- **drafter dflash2**：比 mtp 长测 +7.7%（p-cores 下）。
- **suffix-draft 6**（默认 3）：+4~5%。
- **route-tail-skip 6**（有损路由，借 PolyStrata tail-skip 思路）：+18~23%，质量 −2 题。
- **adapt-swaps 16**（原 32）：短测 +4.9%，长测 −1.3% → 短上下文有利。
- **磁盘会话缓存**：见下。
- adapt-decay 0.98（1.0 会换话题掉命中 −14%，已回退）；kv nvfp4、spec 6、ctx 262144、vram-reserve 256、checkpoint-pool 512、ram-reserve 1024、resident-experts。

### 磁盘会话缓存（2026-12-21 新增，实测生效）

- `conversation-cache-disk-mib: 16384`（16GiB 预算）+ `conversation-cache-dir: C:\Qwen4-Basalt\conv-cache` + `conversation-cache-disk-queue-mib: 6144` + `conversation-idle-seconds: 180`（空闲 3 分钟会话离开 VRAM 落盘）。
- 实测：`16:03:35 conversation cache: read 105283 tokens from disk in 241.5 ms (0.94 GB of state)` → 恢复 105283 tokens 425 ms；空闲 181s 的 111054 token 会话离开 VRAM；conv-cache 1.69GB / 54 文件（.bcs）。
- 作用：**停放→恢复（水合）**，重启/空闲后不用重算长前缀。不能做每 token 的磁盘分页（KV 每 token 都要整段读，需要数百 GB/s，SSD 只有几 GB/s）。
- 256K 正常活跃时 KV 在 VRAM（~2GiB），不占 pinned RAM。

### 视觉（vision）

- 模型是图文模型，但 basalt 默认 vision off → `/health images:false`。
- `models[0].vision: "cpu"` → images:true，CPU 编码（慢、省显存）。1×1 红图实测 4.9 秒答「红色」。
- 另有 `dynamic`（借用专家槽，需要余量）/ GPU 编号。

## 注意

- 显存被其它程序/引擎占用会直接杀速度（`expert cache auto ... -> N slots` 会掉、甚至 0）；`/health` 看不出，看日志。
- DSH 的 `contextWindow` 只是 DSH 侧预算，**必须 ≤ 引擎 max_context**（当前 262144）；改 DSH 不会放宽引擎上限。
- 自编译 exe 只含 sm_120；其它卡用 `engine-variants\official-v0.10.0.exe`。
- 未含模型权重（34GB）/ 账号凭据；scripts 硬编码了原机路径，用前改。

详见 `OPTIMIZATIONS.md`。
