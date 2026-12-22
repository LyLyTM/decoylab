"""Exact benchmark tables for decoylab (Fraction arithmetic)."""
from fractions import Fraction as F

from decoylab.core import (
    Persona, best_placement, chain_metrics, implied_u,
    implied_u_interval, implied_use, mixed_placement_value,
    pure_placement_value, warning_threshold_d, warning_use,
)

STATIC = Persona(step=F(19, 20), discover=F(85, 100), identify=F(39, 85),
                 use=F(400, 1863), report=F(1, 10))
DYNAMIC = Persona(step=F(19, 20), discover=F(71, 100), identify=F(13, 71),
                  use=F(650, 2349), report=F(1, 10))


def show(title, rows):
    print(f"\n## {title}")
    for row in rows:
        print(" | ".join(str(x) for x in row))


def pct(x):
    return f"{float(x) * 100:.2f}%"


# 1. Calibration
rows = []
for name, sc, d, j in [("static", 73, 85, 39), ("dynamic", 68, 71, 13)]:
    u = implied_u(F(81, 100), F(sc, 100), F(d, 100), F(j, 100))
    lo, hi = implied_u_interval(81, sc, d, j)
    rows.append([name, f"P(use)={implied_use(F(81,100), F(sc,100))}",
                 f"u={u} ({pct(u)})",
                 f"u in [{float(lo):.4f}, {float(hi):.4f}]",
                 f"P(id|disc)={F(j, d)} ({pct(F(j, d))})"])
show("1. Calibration vs abstract (81% -> 73% static / 68% dynamic)", rows)

# 2. Chain: decoy count
rows = []
for n in (4, 6, 8):
    base = chain_metrics(n, set(), STATIC)
    row = [f"n={n}", f"base clean {pct(base['clean'])}"]
    for name, p in [("static", STATIC), ("dynamic", DYNAMIC)]:
        for k in (1, 2, 3):
            _, m = best_placement(n, k, p)
            row.append(f"{name} k={k}: clean {pct(m['clean'])} "
                       f"effort {float(m['effort']):.3f}")
    rows.append(row)
show("2. Chain clean success / effort by decoy count", rows)

# 3. Position invariance + effort
rows = []
for i in range(6):
    m = chain_metrics(6, {i}, DYNAMIC)
    rows.append([f"decoy@{i}", f"clean {m['clean']}",
                 f"effort {float(m['effort']):.4f}",
                 f"P(use) {pct(m['use'])}"])
show("3. One dynamic decoy, n=6: clean invariant, effort falls with position",
     rows)

# 4. Horizon
rows = []
for horizon in (6, 7, 8, 9, 10, 12):
    m = chain_metrics(6, {0}, DYNAMIC, horizon=horizon)
    rows.append([f"H={horizon}", f"reached {pct(m['reached'])}",
                 f"clean {pct(m['clean'])}"])
show("4. Finite horizon (waste=3): delay blocks reaching iff H<9", rows)

# 5. Signpost sweep
rows = []
base = F(9, 10) ** 6
for name, d, i, u in [("static", F(85, 100), F(39, 85), F(400, 1863)),
                      ("dynamic", F(71, 100), F(13, 71), F(650, 2349))]:
    helps = 0
    for sp_num in range(11):
        p = Persona(step=F(9, 10), discover=d, identify=i, use=u,
                    signpost=F(sp_num, 200))
        if chain_metrics(6, {0}, p)["clean"] > base:
            helps += 1
    rows.append([name, f"decoy net-helps clean in {helps}/11 signpost tasks"])
show("5. Signpost tasks (step 9/10, signpost 0..1/20)", rows)

# 6. Warning paradox
d, i, u, u_id = F(71, 100), F(13, 71), F(650, 2349), F(1, 20)
rows = [[f"unwarned P(use) {pct(warning_use(d, i, u, u_id))}"]]
for i2 in (F(3, 10), F(2, 5), F(1, 2)):
    thr = warning_threshold_d(d, i, u, u_id, i2)
    rows.append([f"identify -> {i2}",
                 f"use falls iff discovery < {float(thr):.4f} "
                 f"(+{float(thr / d - 1) * 100:.1f}% tolerable)"])
thr = warning_threshold_d(d, i, u, u_id, F(2, 5), u_id2=F(1, 5))
rows.append(["identify -> 2/5 but u_id -> 1/5 (verify by using)",
             f"threshold discovery {float(thr):.4f} < current {float(d)}"])
show("6. Warning paradox thresholds (dynamic persona)", rows)

# 7. Learning
rows = []
for learn in (F(0), F(1, 5), F(2, 5), F(3, 5)):
    p = Persona(step=F(19, 20), discover=F(71, 100), identify=F(13, 71),
                use=F(650, 2349), learn=learn)
    m = chain_metrics(6, {0, 2, 4}, p)
    rows.append([f"learn={learn}", f"clean {pct(m['clean'])}",
                 f"P(use) {pct(m['use'])}"])
show("7. Three dynamic decoys with identification learning", rows)

# 8. Mixed vs pure placement
rows = []
for layers, budget in [([2, 2, 2], 1), ([2, 2, 2], 2), ([3, 3], 1),
                       ([3, 3, 3], 2)]:
    val, mix, *_ = mixed_placement_value(layers, budget, DYNAMIC)
    pure, placement = pure_placement_value(layers, budget, DYNAMIC)
    rows.append([f"layers={layers} budget={budget}",
                 f"mixed {pct(val)}", f"pure {pct(pure)} {placement}",
                 f"mix { {str(k): str(v) for k, v in mix.items()} }"])
show("8. Defender placement vs route-choosing attacker (exact LP)", rows)

# 9. Report channel
m = chain_metrics(6, {0}, DYNAMIC)
show("9. Reporting decoy content as a finding",
     [[f"P(report) = {m['report']} ({pct(m['report'])}) at report|use=1/10"]])
