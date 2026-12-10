#!/usr/bin/env python3
"""剂量-反应图：降级题数 s 对门禁拦截率（留出集），默认 vs 进化配置。

数据只读 results/harness_evolution.json 已落盘的 dose_response_block_rate，
不重算实验。输出 results/harness_evolution_dose.png + .svg。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


def main() -> int:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    exp = json.loads((ROOT / "results" / "harness_evolution.json").read_text(encoding="utf-8"))
    held = exp["heldout"]
    dose_d = held["default"]["dose_response_block_rate"]
    dose_e = held["evolved"]["dose_response_block_rate"]
    xs = [int(k) for k in dose_d]
    plt.figure(figsize=(6.2, 3.6))
    plt.plot(xs, [dose_d[str(x)] for x in xs], marker="o", label="default gate (safety=1)")
    plt.plot(xs, [dose_e[str(x)] for x in xs], marker="s", label="evolved gate (safety=0)")
    plt.axvline(3, color="gray", linestyle="--", linewidth=1)
    plt.text(3.08, 0.08, "preregistered\nregression threshold s≥3", fontsize=8, color="gray")
    plt.xlabel("degraded tasks flipped (s)")
    plt.ylabel("block rate on held-out runs")
    plt.ylim(-0.03, 1.05)
    plt.xticks(xs)
    plt.grid(alpha=0.3)
    plt.legend(fontsize=9)
    plt.tight_layout()
    out_png = ROOT / "results" / "harness_evolution_dose.png"
    out_svg = ROOT / "results" / "harness_evolution_dose.svg"
    plt.savefig(out_png, dpi=180)
    plt.savefig(out_svg)
    print(f"-> {out_png}\n-> {out_svg}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
