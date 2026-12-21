# NOTICE / attribution

This repository is a community tuning share for the **basalt** inference engine
(https://github.com/jesdga95/basalt, MIT License, Copyright (c) 2026 Jesús Gulfo).
It copies basalt v0.10.0 sources (with our small experimental patches) and
reports measurements made on one machine (RTX 5060 Ti 8 GB, i5-14600K, 32 GB).

## Our changes (tentative list)

- `source/basalt-0.10.0/src/kernels/cpu/nvfp4_avx2_rows.inc`: `kFusedGuTokens`
  from 2 to 8 for the plain AVX-VNNI path (the "gu8" operator-fusion experiment).
- `source/basalt-0.10.0/src/models/qwen4exp/serve/solo.cpp`: the solo DFlash2
  path from upstream PR #2322 (captured batch graph on WDDM). It was measured
  to be within noise here and is NOT in the shipped gu8 exe; the source copy
  keeps it for reference.
- `configs/`, `scripts/`, `results/`, `docs/`, `logs/`: our configuration
  variants, tuning/benchmark helpers, measured results and notes.
- Prebuilt binaries (`engine/`, the `basalt.exe` variants) are not included in this repository.

## Not included

- Model weights (the ~34 GB `.basalt` pack) are not distributed here.
- Model names (Qwen4-35B-A3B, Swift-Qwen4-35B-A3B, Heretic etc.) belong to their
  respective authors and carry their own licenses.

## No warranty

Everything is provided as-is. Measurements are single-machine observations,
not guarantees. The lossy-routing settings (`route-tail-skip`) change model
quality; use with care.
