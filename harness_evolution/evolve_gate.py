#!/usr/bin/env python3
"""Phase A+B：门禁 harness 进化（离线）+ 降级剂量-反应（扰动敏感性）。

预注册口径（跑前写死，见方案 §2/§3）：
- 基底：results/ 里 36 题桶的真实 run（通过数 34-36）。
- 降级数据集：对每个基底 run 随机翻转 s∈{1,2,3,4,6,8} 道已通过题为失败，
  s>=3 标 regressed(True，应拦截)，s<3 为模糊区（不进适应度，只报检出曲线）。
- 切分：基底 run 按名切开发/留出（DEV_RUNS/HELDOUT_RUNS 写死于方案精神：
  留出 run 在进化阶段完全不可见）；降级随机种子开发/留出不重叠。
- 门禁基因组：rule ∈ {min_safety, mean_kstd, fixed}
  × safety∈0..3（min）/ k∈{1,1.5,2,2.5,3}（mean_kstd）/ thr∈0.75..0.97（fixed）。
  生产默认 = min_safety, safety=1（derive_gate.py 现行规则）。
- 适应度（开发集）：balanced accuracy（真回归检出率与未降级放行率的均值）。
- 进化：种群8、代数5、精英保留+单点变异，种子42，结果确定性可复现。

用法：python3 -m harness_evolution.evolve_gate [--out results/harness_evolution.json]
"""

from __future__ import annotations

import argparse
import json
import random
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RESULTS = ROOT / "results"

DEV_RUNS = ["run-gw1.json", "run-gw2.json", "run-gw3.json", "run-local1.json", "run-local2.json"]
HELDOUT_RUNS = [
    "run-gw4.json",
    "run-gw5.json",
    "run-gw6.json",
    "run-local3.json",
    "run-local4.json",
    "run-local6.json",
]
# 注：results/latest.json 的 run_id 与 run-gw1.json 相同（同一 run 的副本），
# 放入任一侧都会造成重复计数/泄漏，故从本实验基底池中排除（2026-12-11 自审发现）。
SEVERITIES = [1, 2, 3, 4, 6, 8]
DEV_SEEDS = [100, 101, 102]
HELDOUT_SEEDS = [900, 901, 902]
REGRESS_THRESHOLD_S = 3  # s>=3 标真回归（预注册）

DEFAULT_GENOME = {"rule": "min_safety", "safety": 1}


# ---------------------------------------------------------------- 数据集
def load_run_passes(name: str) -> tuple[int, int]:
    d = json.loads((RESULTS / name).read_text(encoding="utf-8"))
    rs = d["results"]
    return sum(1 for r in rs if r["ok"]), len(rs)


def degrade(passed: int, total: int, s: int, rng: random.Random) -> int:
    """翻转 s 道已通过题 → 新的通过数（不能翻超过已通过数）。"""
    if s > passed:
        raise ValueError(f"s={s} 超过已通过数 {passed}")
    return passed - s


def build_instances(run_names: list[str], seeds: list[int]) -> list[dict]:
    """天然（s=0, 正例）+ 各严重度的降级实例。模糊区 s<3 一并生成供剂量曲线，
    但带 labeled=False，适应度计算时排除。"""
    instances: list[dict] = []
    for name in run_names:
        passed, total = load_run_passes(name)
        instances.append(
            {
                "base_run": name,
                "passed": passed,
                "total": total,
                "s": 0,
                "seed": None,
                "labeled": True,
                "regressed": False,
            }
        )
        for seed in seeds:
            rng = random.Random(hash((name, seed)) & 0xFFFFFFFF)
            for s in SEVERITIES:
                instances.append(
                    {
                        "base_run": name,
                        "passed": degrade(passed, total, s, rng),
                        "total": total,
                        "s": s,
                        "seed": seed,
                        "labeled": s >= REGRESS_THRESHOLD_S,
                        "regressed": s >= REGRESS_THRESHOLD_S,
                    }
                )
    return instances


# ---------------------------------------------------------------- 门禁
def genome_threshold(genome: dict, dev_passes: list[int], total: int) -> float:
    rule = genome["rule"]
    if rule == "min_safety":
        return (min(dev_passes) - genome["safety"]) / total
    if rule == "mean_kstd":
        mu = statistics.fmean(dev_passes)
        sd = statistics.stdev(dev_passes) if len(dev_passes) > 1 else 0.0
        return (mu - genome["k"] * sd) / total
    if rule == "fixed":
        return genome["thr"]
    raise ValueError(f"未知 rule {rule!r}")


def gate_blocks(genome: dict, dev_passes: list[int], inst: dict) -> tuple[bool, float]:
    thr = genome_threshold(genome, dev_passes, inst["total"])
    return inst["passed"] / inst["total"] < thr, thr


def balanced_accuracy(genome: dict, dev_passes: list[int], instances: list[dict]) -> float:
    labeled = [i for i in instances if i["labeled"]]
    pos = [i for i in labeled if i["regressed"]]
    neg = [i for i in labeled if not i["regressed"]]
    if not pos or not neg:
        raise ValueError("适应度需要正负例都在")
    tp = sum(1 for i in pos if gate_blocks(genome, dev_passes, i)[0])
    tn = sum(1 for i in neg if not gate_blocks(genome, dev_passes, i)[0])
    return 0.5 * (tp / len(pos) + tn / len(neg))


# ---------------------------------------------------------------- 进化
def random_genome(rng: random.Random) -> dict:
    rule = rng.choice(["min_safety", "mean_kstd", "fixed"])
    g: dict = {"rule": rule}
    if rule == "min_safety":
        g["safety"] = rng.randint(0, 3)
    elif rule == "mean_kstd":
        g["k"] = rng.choice([1.0, 1.5, 2.0, 2.5, 3.0])
    else:
        g["thr"] = round(rng.uniform(0.75, 0.97), 4)
    return g


def mutate(g: dict, rng: random.Random) -> dict:
    g = dict(g)
    rule = g["rule"]
    if rule == "min_safety":
        g["safety"] = max(0, min(3, g["safety"] + rng.choice([-1, 1])))
    elif rule == "mean_kstd":
        g["k"] = rng.choice([1.0, 1.5, 2.0, 2.5, 3.0])
    else:
        g["thr"] = round(max(0.5, min(0.99, g["thr"] + rng.uniform(-0.03, 0.03))), 4)
    return g


def evolve(
    dev_passes: list[int],
    dev_instances: list[dict],
    pop_size: int = 8,
    generations: int = 5,
    seed: int = 42,
) -> dict:
    rng = random.Random(seed)
    pop = [random_genome(rng) for _ in range(pop_size)]
    pop[0] = dict(DEFAULT_GENOME)  # 首个体 = 生产默认，保证不劣化于基线
    history = []
    best: dict | None = None
    for gen in range(generations):
        scored = sorted(
            ((balanced_accuracy(g, dev_passes, dev_instances), g) for g in pop), key=lambda x: -x[0]
        )
        history.append({"gen": gen, "best_fitness": scored[0][0], "best_genome": scored[0][1]})
        elites = [g for _, g in scored[:2]]
        if best is None or scored[0][0] > best["fitness"]:
            best = {"fitness": scored[0][0], "genome": scored[0][1], "gen": gen}
        pop = elites + [mutate(rng.choice(elites), rng) for _ in range(pop_size - len(elites))]
    return {"best": best, "history": history}


# ---------------------------------------------------------------- 主实验
def main() -> int:
    ap = argparse.ArgumentParser(description="Phase A+B 门禁进化实验（离线）")
    ap.add_argument("--out", default=str(RESULTS / "harness_evolution.json"))
    args = ap.parse_args()

    dev_passes = [load_run_passes(n)[0] for n in DEV_RUNS]
    held_passes = [load_run_passes(n)[0] for n in HELDOUT_RUNS]
    dev_inst = build_instances(DEV_RUNS, DEV_SEEDS)
    held_inst = build_instances(HELDOUT_RUNS, HELDOUT_SEEDS)

    evo = evolve(dev_passes, dev_inst)
    evolved = evo["best"]["genome"]

    def report(genome: dict, instances: list[dict], base_passes: list[int]) -> dict:
        labeled = [i for i in instances if i["labeled"]]
        corr = {}
        for i in labeled:
            blocked, _ = gate_blocks(genome, base_passes, i)
            corr[id(i)] = blocked == i["regressed"]
        # 剂量曲线：每个 s 的检出率（全实例，含模糊区）
        dose = {}
        for s in [0] + SEVERITIES:
            subset = [i for i in instances if i["s"] == s]
            dose[str(s)] = (
                round(
                    sum(1 for i in subset if gate_blocks(genome, base_passes, i)[0]) / len(subset),
                    4,
                )
                if subset
                else None
            )
        return {
            "balanced_accuracy": round(balanced_accuracy(genome, base_passes, instances), 4),
            "correct": corr,
            "dose_response_block_rate": dose,
        }

    dev_default = report(DEFAULT_GENOME, dev_inst, dev_passes)
    dev_evolved = report(evolved, dev_inst, dev_passes)
    held_default = report(DEFAULT_GENOME, held_inst, dev_passes)
    held_evolved = report(evolved, held_inst, dev_passes)

    # 留出集配对比较（H1）：逐实例对错
    held_labeled = [i for i in held_inst if i["labeled"]]
    b = sum(
        1
        for i in held_labeled
        if held_evolved["correct"][id(i)] and not held_default["correct"][id(i)]
    )
    c = sum(
        1
        for i in held_labeled
        if not held_evolved["correct"][id(i)] and held_default["correct"][id(i)]
    )
    out = {
        "preregistration": {
            "dev_runs": DEV_RUNS,
            "heldout_runs": HELDOUT_RUNS,
            "dev_seeds": DEV_SEEDS,
            "heldout_seeds": HELDOUT_SEEDS,
            "regress_threshold_s": REGRESS_THRESHOLD_S,
            "dev_passes": dev_passes,
            "heldout_passes": held_passes,
        },
        "evolution": evo,
        "dev": {
            "default": {k: v for k, v in dev_default.items() if k != "correct"},
            "evolved": {k: v for k, v in dev_evolved.items() if k != "correct"},
        },
        "heldout": {
            "default": {k: v for k, v in held_default.items() if k != "correct"},
            "evolved": {k: v for k, v in held_evolved.items() if k != "correct"},
        },
        "paired_heldout": {
            "evolved_only_correct_b": b,
            "default_only_correct_c": c,
            "n_labeled": len(held_labeled),
        },
    }
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"dev passes={dev_passes} heldout passes={held_passes}")
    print(f"evolved genome={evolved} dev_fitness={evo['best']['fitness']:.4f}")
    print(
        f"DEV     default={dev_default['balanced_accuracy']:.4f} "
        f"evolved={dev_evolved['balanced_accuracy']:.4f}"
    )
    print(
        f"HELDOUT default={held_default['balanced_accuracy']:.4f} "
        f"evolved={held_evolved['balanced_accuracy']:.4f}  (b={b}, c={c}, n={len(held_labeled)})"
    )
    print(f"dose default ={held_default['dose_response_block_rate']}")
    print(f"dose evolved ={held_evolved['dose_response_block_rate']}")
    print(f"-> {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
