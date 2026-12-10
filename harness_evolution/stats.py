#!/usr/bin/env python3
"""统计裁决：McNemar 精确检验（配对）+ balanced-acc 差值的 bootstrap CI。

口径全部按预注册（方案 §2）：H1 留出集配对比较；差异不显著就报不显著。
纯标准库，种子固定可复现。用法：python3 -m harness_evolution.stats
"""

from __future__ import annotations

import json
import math
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from harness_evolution.evolve_gate import (  # noqa: E402
    DEFAULT_GENOME,
    HELDOUT_RUNS,
    HELDOUT_SEEDS,
    balanced_accuracy,
    build_instances,
    gate_blocks,
    load_run_passes,
    DEV_RUNS,
)


def mcnemar_exact(b: int, c: int) -> float:
    """双侧精确 McNemar：二项分布在 n=b+c 上、p=0.5 的尾部概率。"""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    tail = sum(math.comb(n, i) for i in range(k + 1)) * (0.5**n)
    return min(1.0, 2 * tail)


def bootstrap_diff_ci(
    default_ok: list[bool],
    evolved_ok: list[bool],
    pos_flags: list[bool],
    n_boot: int = 2000,
    seed: int = 7,
) -> tuple[float, float]:
    """按实例（分层：正/负例内）重抽，算 balanced-acc 差值的 95% CI。

    default_ok/evolved_ok 为逐实例"判定与标签一致"；pos_flags 为真回归标签。
    """
    rng = random.Random(seed)
    pos_idx = [i for i, p in enumerate(pos_flags) if p]
    neg_idx = [i for i, p in enumerate(pos_flags) if not p]

    def bal_acc(ok_list: list[bool], idxs: list[int]) -> float:
        pos = [ok_list[i] for i in idxs if pos_flags[i]]
        neg = [ok_list[i] for i in idxs if not pos_flags[i]]
        return 0.5 * (statistics.fmean(pos) + statistics.fmean(neg))

    diffs = []
    all_idx = list(range(len(pos_flags)))
    for _ in range(n_boot):
        idxs = [rng.choice(pos_idx) for _ in pos_idx] + [rng.choice(neg_idx) for _ in neg_idx]
        diffs.append(bal_acc(evolved_ok, idxs) - bal_acc(default_ok, idxs))
    diffs.sort()
    return diffs[int(0.025 * n_boot)], diffs[int(0.975 * n_boot) - 1]


def main() -> int:
    exp = json.loads((ROOT / "results" / "harness_evolution.json").read_text(encoding="utf-8"))
    evolved = exp["evolution"]["best"]["genome"]
    dev_passes = [load_run_passes(n)[0] for n in DEV_RUNS]
    held = [i for i in build_instances(HELDOUT_RUNS, HELDOUT_SEEDS) if i["labeled"]]

    def correctness(genome: dict) -> list[bool]:
        return [gate_blocks(genome, dev_passes, i)[0] == i["regressed"] for i in held]

    d_ok = correctness(DEFAULT_GENOME)
    e_ok = correctness(evolved)
    b = sum(1 for d, e in zip(d_ok, e_ok) if e and not d)
    c = sum(1 for d, e in zip(d_ok, e_ok) if d and not e)
    p_val = mcnemar_exact(b, c)
    lo, hi = bootstrap_diff_ci(d_ok, e_ok, [i["regressed"] for i in held])
    diff = balanced_accuracy(evolved, dev_passes, held) - balanced_accuracy(
        DEFAULT_GENOME, dev_passes, held
    )
    verdict = (
        "H1 支持（留出集显著优于默认）"
        if p_val < 0.05
        else "H1 不显著：方向为正但证据不足，按预注册报负/弱结果"
    )
    out = {
        "evolved_genome": evolved,
        "default_genome": DEFAULT_GENOME,
        "n_labeled_heldout": len(held),
        "b_evolved_only": b,
        "c_default_only": c,
        "mcnemar_exact_p_two_sided": round(p_val, 4),
        "balanced_acc_diff": round(diff, 4),
        "bootstrap95_ci_diff": [round(lo, 4), round(hi, 4)],
        "verdict": verdict,
    }
    print(json.dumps(out, ensure_ascii=False, indent=2))
    (ROOT / "results" / "harness_evolution_stats.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
