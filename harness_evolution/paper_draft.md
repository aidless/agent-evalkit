# Does Evolving the Gate Help? A Small, Preregistered Test of Harness Evolution for Agent Evaluation Gates

**Liu Zewen** · Draft 2026-12-11 · Workshop/preprint draft — **not submitted, not peer reviewed**

> Status note (honest label, per project discipline): this is a small offline
> study. The headline result is *weak/null*: evolution found a one-parameter
> shift whose held-out gain is not statistically significant. We report it
> as preregistered, with the mechanism, rather than upgrading the claim.

## Abstract

Recent work evolves agent harnesses themselves — prompts, hints, and loop
policies — instead of model weights. We ask a narrower, cheaper question
for the *evaluation* harness: given recorded runs of a tool-calling agent,
can a small evolutionary search over gate-threshold rules beat the
hand-derived production gate on held-out runs, under synthetic degradation
with known ground-truth severity? We preregistered the split (development
vs held-out base runs, disjoint degradation seeds), labels (≥3 flipped
tasks = material regression), and fitness (balanced accuracy) before
running. Evolution (population 8, 5 generations, seed 42) selected
`safety=0` in the existing min-based rule, shifting the threshold by
exactly one task (33/36 → 34/36). On held-out labeled instances (n=78)
balanced accuracy rose from 0.9792 to 1.0000, but the paired difference
rests on 3 discordant instances (McNemar exact p=0.25; bootstrap 95% CI
for the difference [0.000, 0.049]). Per our preregistered mechanism rule,
a gain explainable by a single parameter is reported as *parameter tuning
found by search*, not as evidence that evolution per se helps. A
dose–response analysis shows the evolved gate's detection curve is the
default curve shifted left by exactly one flipped task. Sensitivity:
the advantage vanishes if material regression is defined as ≥4 flips.

## 1. Introduction

Harness evolution has become a visible 2026 theme: hint generators evolve
agent scaffolds (EvoHint, arXiv:2612.15347), recursive self-improvement
of harnesses is studied directly (arXiv:2612.15249, 2612.15230), and
long-horizon trajectory evaluation increasingly replaces single-turn
benchmarks (arXiv:2612.15367). Most such work evolves the *agent-facing*
harness and requires live model calls per candidate.

### 1.1 Task-family boundary: AppWorld-level gains are not training-stack RSI

Harness-evolution results are often read as evidence for recursive
self-improvement. They are not, unless the task family matches. Two 2026
results make the gap concrete:

| dimension | AppWorld-level harness evolution (HarnessWorld, arXiv:2612.15249) | 8-GPU training-stack RSI (Mini-Frontier-Lab, arXiv:2612.17333) |
|---|---|---|
| tasks | short tool-use episodes in a simulated app environment | 29 long-horizon, open-ended research tasks on real LLM training stacks (pre-training, mid-training, SFT, RL, RLHF) |
| compute | model-call budget on AppWorld/ScienceWorld | an 8-GPU node per task; chain-of-environments carries a deliverable across tasks |
| evaluation unit | Task Goal Completion / Mean Final Score | human-expert frontier bar per task; pass@1 at the bar |
| strongest reported result | AppWorld overall TGC 33.0% -> **63.6%** (full evaluation 61.9%) | best of 8 frontier models: **3.4% pass@1** |
| what it supports | a search/world-model method can reduce scored executions and improve short-task completion | current frontier models are far from automating a real training-stack R&D loop |
| what it does **not** support | any claim about training-stack RSI, long-horizon research, or 8-GPU workflows | any claim that harness evolution is useless on short tool tasks |

The two numbers come from different instruments. HarnessWorld's 63.6% is an
AppWorld Task Goal Completion under its own protocol; MFL's 3.4% is pass@1 at a
human expert bar on 29 training-stack tasks. Neither substitutes for the other,
and a gain in one task family is not evidence of a gain in the other. The claims
in this paper are therefore bounded to the task family we actually evaluate; when
we report harness-evolution gains, they are AppWorld-level claims, not RSI claims.

Sources (both abs pages checked 2026-12-11): HarnessWorld arXiv:2612.15249
(submitted 2026-12-09; TGC table quoted from
`notes/2026-12-11-精读-HarnessWorld-harness自进化世界模型.md:38`); MFL
arXiv:2612.17333 (submitted 2026-12-10; abstract).

We study the complementary, zero-call corner: the *gate* that decides
whether a new agent run may replace a baseline. Our production gate
(`derive_gate.py`) derives its threshold from historical runs,
`threshold = (min_passed − safety)/total`, with `safety=1` chosen by hand.
Question: can search over a small rule family find a better gate on
held-out data — or does "evolution" merely rediscover a one-step
parameter shift on a handful of instances?

## 2. Method

**Base runs.** 11 distinct recorded 36-task runs of a zero-dependency
tool-calling agent (gateway and local backends, Nov 2026): per-run pass
counts 34–36/36. (`results/latest.json` is a byte-copy of run gw1 — same
run_id — and was excluded from the pool after adversarial self-review
found the duplicate; see REVIEW.md.)
Development base runs: gw1–3, local1–2 (passes 35,36,34,35,35).
Held-out base runs: gw4–6, local3–4, local6 (36,35,34,35,35,35).
The split was fixed in code constants before evolution ran.

**Synthetic degradation.** For each base run and each seed, flip
s ∈ {1,2,3,4,6,8} passed tasks to failed. Ground truth: s ≥ 3 is
*material regression* (should block); undegraded runs should pass;
s ∈ {1,2} is a preregistered gray zone excluded from fitness and reported
only as a detection (dose–response) curve. Degradation seeds are disjoint
between development (100–102) and held-out (900–902) sets.

**Gate genome.** Rule family: `min_safety` (threshold from minimum
baseline pass count minus `safety ∈ {0,1,2,3}`), `mean_kstd`
(mean − k·sd, k ∈ {1,1.5,2,2.5,3}), or `fixed` threshold ∈ [0.75, 0.97].
The production default is `min_safety, safety=1`. A run is blocked iff
its pass rate falls below the threshold.

**Evolution.** Population 8 (individual 0 = production default, so the
search cannot end below baseline on the development fitness), 5
generations, elite-2 retention with single-parameter mutation, RNG seed
42. Fitness = balanced accuracy on labeled development instances.

**Statistics.** Primary comparison: paired correctness of evolved vs
default gate on labeled held-out instances — exact two-sided McNemar,
plus a stratified bootstrap 95% CI (2000 resamples, seed 7) for the
balanced-accuracy difference. Mechanism rule (preregistered as H3): if
the evolved genome differs from default in one parameter and the dose
curve is a pure shift, downgrade the claim to parameter tuning.

## 3. Results

**Evolution outcome.** Best development fitness 1.0000, genome
`{rule: min_safety, safety: 0}` — i.e. threshold = historical minimum
itself (34/36 = 0.944) instead of minimum-minus-one (33/36 = 0.917).

| Set | Default (safety=1) | Evolved (safety=0) |
|---|---|---|
| Development balanced acc. | 0.9750 | 1.0000 |
| Held-out balanced acc. | 0.9792 | 1.0000 |

**Held-out paired test (H1).** n=78 labeled instances; evolved-only-correct
b=3, default-only-correct c=0; McNemar exact **p=0.25**; balanced-acc
difference **+0.0208**, bootstrap 95% CI **[0.000, 0.049]**. Direction is
positive; evidence is insufficient. We therefore do **not** claim a
significant improvement (verdict string in
`results/harness_evolution_stats.json` says exactly this).

**Dose–response (Phase B).** Block rate vs flipped tasks s on held-out
instances:

| s | 0 | 1 | 2 | 3 | 4 | 6 | 8 |
|---|---|---|---|---|---|---|---|
| Default | 0.000 | 0.000 | 0.167 | 0.833 | 1.000 | 1.000 | 1.000 |
| Evolved | 0.000 | 0.167 | 0.833 | 1.000 | 1.000 | 1.000 | 1.000 |

The evolved curve is the default curve shifted left by exactly one
task — the arithmetic fingerprint of the safety 1→0 change (H3
mechanism confirmed: single parameter). All three discordant held-out
instances are s=3 degradations of 36/36 base runs landing exactly on
the old threshold (33/36, not < 33/36).

**Label sensitivity.** If material regression is defined as s≥4, both
gates are perfect (balanced acc. 1.0000) and the advantage vanishes; if
s≥2 (including the preregistered gray zone), balanced acc. is 0.9833 vs
0.9000. The reported effect therefore lives entirely in the boundary
band s=3 — precisely where the two thresholds differ.

## 4. Discussion

Three lessons, in decreasing order of comfort:

1. **The hand-derived gate was already near the identifiable optimum.**
   With base runs spanning only 34–36 passes, any threshold in
   (33/36, 34/36] separates the development data perfectly; evolution
   had at most one task of headroom to find, and found it.
2. **"Evolution" here is a search narrative around a 1-D boundary.**
   The genome space contains the answer as a neighbor of the default;
   five generations of population search were not needed to reach it —
   a safety sweep would. Reporting this honestly is the point of the
   exercise: harness-evolution claims should be required to show the
   dose–response shift and a mechanism check (our H3), not only a
   before/after score.
3. **Boundary-band effects are statistically fragile.** The entire
   held-out advantage is 3 instances at exactly the old threshold.
   McNemar p=0.25 and CI including 0 are the correct summaries; a
   larger base-run pool with wider pass-count spread is required before
   any evolution-vs-default claim can be powered.

## 5. Limitations

- Degradation is synthetic (independent task flips); real regressions
  are correlated and tool-specific. Flip-based ground truth measures
  gate sensitivity to *count* drops, not to failure-mode changes.
- Base runs come from one agent family and one task set (36 tasks);
  thresholds may not transfer across backends or task distributions.
- The materiality cutoff (s≥3) is a judgment, preregistered but still a
  judgment; §3 reports sensitivity to s≥2 and s≥4.
- We evolve only the gate, not agent-facing hints/prompts (that requires
  live model calls; a budgeted follow-up is sketched in the repo plan).
  Nothing here speaks to EvoHint-style agent-harness evolution proper.
- Replay-based counterfactuals were considered and rejected for the
  agent loop: replayed responses are conditioned on unperturbed tool
  results, so flip measurements would conflate model and harness
  sensitivity. Our perturbation is therefore applied at the outcome
  level (pass counts), where the gate is the only mechanism under test.

## 6. Reproducibility

```bash
git clone https://github.com/aidless/agent-evalkit && cd agent-evalkit
python3 -m harness_evolution.evolve_gate   # Phase A+B experiment → results/harness_evolution.json
python3 -m harness_evolution.stats         # McNemar + bootstrap CI → results/harness_evolution_stats.json
python3 -m harness_evolution.plot_dose     # dose–response figure → results/harness_evolution_dose.{png,svg}
python3 -m pytest -q                       # 85 passed (incl. 7 harness-evolution tests)
```

Genomes, splits, seeds, and the full evolution history are in
`results/harness_evolution.json`. Code: `harness_evolution/evolve_gate.py`,
`stats.py`, `plot_dose.py`. Preregistration: workspace
`notes/2026-12-11-harness自进化研究方案.md`.

## References (selection)

- EvoHint: Evolving Agent Harnesses through a Learnable Hint Generator. arXiv:2612.15347.
- HarnessWorld: Learning to Look Ahead for Efficient Recursive Self-Improvement of Agent Harnesses. arXiv:2612.15249.
- Rethinking Search Agents Beyond Weights: Harness Evolution via Recursive Self-Improvement. arXiv:2612.15230.
- CATCH: Counterfactual Assessment of Trajectory Context Handling for Long-Horizon Agents. arXiv:2612.15367.
- FantasticML: Expert-Verified Evaluation of Agents at the Frontier of ML Research. arXiv:2612.03329.
