"""harness_evolution 纯函数测试：确定性、默认门公式、降级标签、McNemar 已知值。"""

import unittest

from harness_evolution.evolve_gate import (
    DEFAULT_GENOME,
    DEV_RUNS,
    build_instances,
    degrade,
    evolve,
    genome_threshold,
    load_run_passes,
    balanced_accuracy,
)
from harness_evolution.stats import bootstrap_diff_ci, mcnemar_exact


class TestGateMath(unittest.TestCase):
    def test_default_threshold_matches_derive_rule(self):
        # 历史最差 34、safety=1、36 题 → 33/36（derive_gate.py 同口径）
        thr = genome_threshold(DEFAULT_GENOME, [35, 36, 34], 36)
        self.assertAlmostEqual(thr, 33 / 36)

    def test_evolved_safety0_threshold_is_min_itself(self):
        thr = genome_threshold({"rule": "min_safety", "safety": 0}, [35, 34], 36)
        self.assertAlmostEqual(thr, 34 / 36)

    def test_degrade_bounds(self):
        import random

        self.assertEqual(degrade(35, 36, 3, random.Random(1)), 32)
        with self.assertRaises(ValueError):
            degrade(2, 36, 3, random.Random(1))

    def test_labels_only_s_ge_3(self):
        inst = build_instances(DEV_RUNS[:1], seeds=[100])
        by_s = {}
        for i in inst:
            by_s.setdefault(i["s"], set()).add(i["regressed"] if i["labeled"] else None)
        self.assertEqual(by_s[0], {False})
        self.assertEqual(by_s[1], {None})  # 模糊区不进适应度
        self.assertEqual(by_s[3], {True})


class TestEvolution(unittest.TestCase):
    def test_deterministic_same_seed(self):
        dev_passes = [load_run_passes(n)[0] for n in DEV_RUNS]
        inst = build_instances(DEV_RUNS, seeds=[100, 101, 102])
        r1 = evolve(dev_passes, inst)
        r2 = evolve(dev_passes, inst)
        self.assertEqual(r1["best"], r2["best"])
        self.assertGreaterEqual(
            r1["best"]["fitness"], balanced_accuracy(DEFAULT_GENOME, dev_passes, inst) - 1e-9
        )


class TestStats(unittest.TestCase):
    def test_mcnemar_known_values(self):
        self.assertEqual(mcnemar_exact(0, 0), 1.0)
        self.assertAlmostEqual(mcnemar_exact(3, 0), 0.25)
        self.assertAlmostEqual(mcnemar_exact(9, 1), 0.021484375)

    def test_bootstrap_ci_identical_is_zero(self):
        ok = [True] * 20 + [False] * 20
        flags = [True] * 20 + [False] * 20
        lo, hi = bootstrap_diff_ci(ok, ok, flags, n_boot=200)
        self.assertEqual((lo, hi), (0.0, 0.0))


if __name__ == "__main__":
    unittest.main()
