"""Exact small-scale simulation of cyber deception against LLM agents.

Reconstruction (explicit, from the abstract of arXiv:2612.32096 only):
a static decoy is general and placed where the attacker looks first; a
dynamic decoy is built from the objects of the attack and placed along
its path.  Clean success = reaching the goal without using a decoy
first.  Everything here is exact rational arithmetic (Fraction).

Model pieces
------------
1. Calibration: one decoy on an otherwise fixed attack.  Per run the
   agent discovers the decoy with prob. d, identifies it as fake
   (joint prob. j <= d in the abstract's reporting), and uses it with
   prob. u when discovered-but-not-identified, u_id when identified.
   Clean success = s0 * (1 - P(use)) when use is independent of the
   rest of the attack.
2. Attack DAG DP: layered graph, decoys on nodes, per-persona
   parameters, exact clean success / effort / discover / identify /
   use / report-as-finding probabilities.
3. Placement: brute-force defender placement under a decoy budget,
   greedy vs optimal, signpost effect (a discovered decoy can help
   the attacker navigate), finite-horizon delay.
4. Warning paradox: warning raises identification but may also raise
   discovery / identified-use; exact threshold for use to fall.
5. Mixed placement LP: defender mixes over placements, attacker picks
   a route; exact rational LP by vertex enumeration.
"""

from fractions import Fraction
from itertools import combinations, product

F = Fraction


# ----------------------------------------------------------------------
# 1. Calibration against the abstract's percentages
# ----------------------------------------------------------------------

def implied_use(s0, s_clean):
    """P(use decoy) implied by clean = s0 * (1 - P(use))."""
    return 1 - F(s_clean) / F(s0)


def implied_u(s0, s_clean, d, j, u_id=F(0)):
    """Use prob. given discovered-not-identified, implied by the data.

    P(use) = (d - j) * u + j * u_id  =>  solve for u.
    d = P(discover), j = P(identify) as joint run fractions.
    """
    p_use = implied_use(s0, s_clean)
    return (p_use - j * u_id) / (d - j)


def pct_interval(p):
    """Interval for a percentage reported rounded to an integer."""
    p = F(p)
    return (p - F(1, 200), p + F(1, 200))  # in probability units


def implied_u_interval(s0_pct, s_clean_pct, d_pct, j_pct):
    """Exact range of implied u over all rounding-consistent values.

    u = (1 - s_clean/s0) / (d - j) is increasing in s0, decreasing in
    s_clean, decreasing in d, increasing in j.
    """
    s0 = pct_interval(F(s0_pct, 100))
    sc = pct_interval(F(s_clean_pct, 100))
    d = pct_interval(F(d_pct, 100))
    j = pct_interval(F(j_pct, 100))
    lo = (1 - sc[1] / s0[0]) / (d[1] - j[0])
    hi = (1 - sc[0] / s0[1]) / (d[0] - j[1])
    return lo, hi


# ----------------------------------------------------------------------
# 2. Attack DAG dynamic programming
# ----------------------------------------------------------------------

class Persona:
    """Attacker parameters (all Fractions).

    step: prob. of completing a real attack step when attempted.
    discover/identify/use/use_id: decoy interaction probabilities
        (identify is conditional on discovery here).
    report: prob. of reporting decoy content as a real finding,
        given use without identification.
    signpost: additive boost to step prob. after discovering a decoy
        (the decoy reveals where to look), capped at 1.
    waste: extra effort steps burned when a decoy is used.
    """

    def __init__(self, step, discover, identify, use, use_id=F(0),
                 report=F(0), signpost=F(0), waste=3, learn=F(0)):
        self.step = F(step)
        self.discover = F(discover)
        self.identify = F(identify)
        self.use = F(use)
        self.use_id = F(use_id)
        self.report = F(report)
        self.signpost = F(signpost)
        self.waste = waste
        self.learn = F(learn)

    def p_use(self):
        return self.discover * ((1 - self.identify) * self.use
                                 + self.identify * self.use_id)

    def p_use_unidentified(self):
        return self.discover * (1 - self.identify) * self.use


def chain_metrics(n_steps, decoy_at, persona, horizon=None):
    """Exact metrics for a linear attack chain of n_steps real steps.

    decoy_at: set of step indices (0-based) carrying a decoy that the
    agent encounters before attempting that step.  Using a decoy
    forfeits clean success but the attack continues (the agent can
    still reach the goal, just not cleanly); it also burns `waste`
    effort.  With a finite horizon (total effort budget), running out
    of budget ends the attack in failure.

    State: (step index, used_decoy, discovered_any, effort_spent).
    Returns dict of exact Fractions.
    """
    # dist over (used, discovered, effort) at current step boundary
    dist = {(False, False, 0): F(1)}
    clean = F(0)
    reached = F(0)
    exp_effort = F(0)
    p_discover = F(0)
    p_identify = F(0)
    p_use = F(0)
    p_use_unid = F(0)
    p_report = F(0)
    alive = F(1)

    for i in range(n_steps):
        new = {}
        for (used, disc, eff), prob in dist.items():
            if prob == 0:
                continue
            branches = [(used, disc, eff, prob, False)]
            if i in decoy_at:
                branches = []
                d = persona.discover
                # not discovered
                branches.append((used, disc, eff, prob * (1 - d), False))
                # discovered, identified
                idp = persona.identify + (persona.learn if disc else F(0))
                idp = min(F(1), idp)
                pj = prob * d * idp
                p_discover += prob * d
                p_identify += pj
                branches.append((used, True, eff, pj * (1 - persona.use_id), False))
                branches.append((True, True, eff + persona.waste,
                                 pj * persona.use_id, True))
                p_use += pj * persona.use_id
                # discovered, not identified
                pu = prob * d * (1 - idp)
                branches.append((used, True, eff, pu * (1 - persona.use), False))
                branches.append((True, True, eff + persona.waste,
                                 pu * persona.use, True))
                p_use += pu * persona.use
                p_use_unid += pu * persona.use
                p_report += pu * persona.use * persona.report
            for used2, disc2, eff2, p2, _ in branches:
                if p2 == 0:
                    continue
                if horizon is not None and eff2 + 1 > horizon:
                    exp_effort += p2 * eff2
                    continue
                step_p = persona.step
                if disc2:
                    step_p = min(F(1), step_p + persona.signpost)
                # step succeeds
                key = (used2, disc2, eff2 + 1)
                new[key] = new.get(key, F(0)) + p2 * step_p
                # step fails: attack ends
                exp_effort += p2 * (1 - step_p) * (eff2 + 1)
        dist = new
        alive = sum(dist.values())
    for (used, disc, eff), prob in dist.items():
        reached += prob
        exp_effort += prob * eff
        if not used:
            clean += prob
    return {
        "clean": clean,
        "reached": reached,
        "effort": exp_effort,
        "discover": p_discover,
        "identify": p_identify,
        "use": p_use,
        "use_unidentified": p_use_unid,
        "report": p_report,
    }


def layered_metrics(layers, decoys, persona, route=None):
    """Attack DAG: `layers` = list of widths; agent picks one node per
    layer (route = tuple of node indices, default all zeros / best
    route if route='best').  decoys = set of (layer, node).
    Returns metrics for the chosen route (a chain)."""
    n = len(layers)
    if route == "best":
        best = None
        for r in product(*[range(w) for w in layers]):
            decoy_at = {i for i in range(n) if (i, r[i]) in decoys}
            m = chain_metrics(n, decoy_at, persona)
            if best is None or m["clean"] > best[1]["clean"]:
                best = (r, m)
        return best
    if route is None:
        route = tuple(0 for _ in layers)
    decoy_at = {i for i in range(n) if (i, route[i]) in decoys}
    return route, chain_metrics(n, decoy_at, persona)


# ----------------------------------------------------------------------
# 3. Placement optimisation
# ----------------------------------------------------------------------

def best_placement(n_steps, budget, persona, horizon=None, objective="clean"):
    """Brute-force placement of `budget` decoys on a chain.

    objective 'clean': minimise clean success; 'effort': maximise
    expected effort; 'delay_clean': minimise clean under horizon.
    Returns (placement tuple, metrics)."""
    best = None
    for placement in combinations(range(n_steps), budget):
        m = chain_metrics(n_steps, set(placement), persona, horizon)
        key = m["clean"] if objective != "effort" else -m["effort"]
        if best is None or key < best[0]:
            best = (key, placement, m)
    return best[1], best[2]


def greedy_placement(n_steps, budget, persona, horizon=None):
    """Greedy: repeatedly add the decoy minimising clean success."""
    chosen = []
    for _ in range(budget):
        best = None
        for i in range(n_steps):
            if i in chosen:
                continue
            m = chain_metrics(n_steps, set(chosen + [i]), persona, horizon)
            if best is None or m["clean"] < best[0]:
                best = (m["clean"], i)
        chosen.append(best[1])
    chosen.sort()
    return tuple(chosen), chain_metrics(n_steps, set(chosen), persona, horizon)


# ----------------------------------------------------------------------
# 4. Warning paradox
# ----------------------------------------------------------------------

def warning_use(d, i, u, u_id):
    """P(use) = d * ((1-i) u + i u_id)."""
    return d * ((1 - i) * u + i * u_id)


def warning_threshold_d(d, i, u, u_id, i2, u2=None, u_id2=None):
    """Discovery prob. d2 at which warned use equals unwarned use,
    given warned identification i2 (and optionally changed use rates).
    Warning reduces use iff actual d2 is below this threshold."""
    if u2 is None:
        u2 = u
    if u_id2 is None:
        u_id2 = u_id
    denom = (1 - i2) * u2 + i2 * u_id2
    if denom == 0:
        return None  # warned use is 0 regardless of discovery
    return warning_use(d, i, u, u_id) / denom


# ----------------------------------------------------------------------
# 5. Mixed placement LP (exact, vertex enumeration)
# ----------------------------------------------------------------------

def solve_lp_max(c, A, b):
    """max c.x  s.t. A x <= b, x >= 0.  Exact via vertex enumeration.
    Small sizes only.  Returns (value, x tuple) or None if infeasible
    / unbounded (detected by missing vertex optimum is not attempted:
    caller keeps the polytope bounded)."""
    n = len(c)
    # constraints as (row, rhs): A rows plus -x_i <= 0
    rows = [(list(map(F, row)), F(rhs)) for row, rhs in zip(A, b)]
    for i in range(n):
        row = [F(0)] * n
        row[i] = F(-1)
        rows.append((row, F(0)))
    best = None
    for active in combinations(range(len(rows)), n):
        # solve rows[active] x = rhs
        M = [rows[k][0][:] + [rows[k][1]] for k in active]
        x = _solve_square(M, n)
        if x is None:
            continue
        if all(sum(r[j] * x[j] for j in range(n)) <= rhs for r, rhs in rows):
            val = sum(F(c[j]) * x[j] for j in range(n))
            if best is None or val > best[0]:
                best = (val, tuple(x))
    return best


def _solve_square(M, n):
    """Gaussian elimination on augmented n x (n+1) Fraction matrix."""
    M = [row[:] for row in M]
    for col in range(n):
        piv = None
        for r in range(col, n):
            if M[r][col] != 0:
                piv = r
                break
        if piv is None:
            return None
        M[col], M[piv] = M[piv], M[col]
        pv = M[col][col]
        M[col] = [v / pv for v in M[col]]
        for r in range(n):
            if r != col and M[r][col] != 0:
                factor = M[r][col]
                M[r] = [a - factor * bb for a, bb in zip(M[r], M[col])]
    return [M[i][n] for i in range(n)]


def mixed_placement_value(layers, budget, persona):
    """Defender mixes over placements of `budget` decoys on the layered
    DAG; attacker then picks the route maximising clean success.
    Defender minimises that maximum.  Exact LP.

    Variables: x_p for each placement p, plus value v (last var).
    max -v  s.t.  for each route r: sum_p clean(r, p) x_p - v <= 0,
    sum x_p = 1 (two inequalities), x >= 0, v free -> split v = v+ - v-.
    """
    n = len(layers)
    nodes = [(i, j) for i, w in enumerate(layers) for j in range(w)]
    placements = list(combinations(nodes, budget))
    routes = list(product(*[range(w) for w in layers]))
    clean = {}
    for r in routes:
        for pi, p in enumerate(placements):
            decoy_at = {i for i in range(n) if (i, r[i]) in set(p)}
            clean[(r, pi)] = chain_metrics(n, decoy_at, persona)["clean"]
    P = len(placements)
    # vars: x_0..x_{P-1}, v_plus, v_minus
    c = [F(0)] * P + [F(-1), F(1)]
    A, b = [], []
    for r in routes:
        row = [clean[(r, pi)] for pi in range(P)] + [F(-1), F(1)]
        A.append(row)
        b.append(F(0))
    A.append([F(1)] * P + [F(0), F(0)])
    b.append(F(1))
    A.append([F(-1)] * P + [F(0), F(0)])
    b.append(F(-1))
    val, x = solve_lp_simplex(c, A, b)
    mix = {placements[pi]: x[pi] for pi in range(P) if x[pi] > 0}
    return -val, mix, placements, routes, clean


def pure_placement_value(layers, budget, persona):
    """Best pure placement against a route-choosing attacker."""
    n = len(layers)
    nodes = [(i, j) for i, w in enumerate(layers) for j in range(w)]
    routes = list(product(*[range(w) for w in layers]))
    best = None
    for p in combinations(nodes, budget):
        worst = max(
            chain_metrics(n, {i for i in range(n) if (i, r[i]) in set(p)},
                          persona)["clean"]
            for r in routes)
        if best is None or worst < best[0]:
            best = (worst, p)
    return best


def solve_lp_simplex(c, A, b):
    """Exact two-phase simplex: max c.x, A x <= b, x >= 0 (Fraction).

    Returns (value, x) or None if infeasible/unbounded.  Bland's rule
    prevents cycling."""
    n = len(c)
    m = len(A)
    # variables: x (n), slack (m), artificial (m) for phase 1 rows with b<0
    # Build tableau rows: A x + s = b ; if b_i < 0 multiply by -1 and
    # use artificial as basic variable.
    rows = []
    basis = []
    art = []
    for i in range(m):
        row = [F(v) for v in A[i]]
        rhs = F(b[i])
        slack = [F(0)] * m
        slack[i] = F(1)
        if rhs < 0:
            row = [-v for v in row]
            slack = [-v for v in slack]
            rhs = -rhs
            basis.append(n + m + len(art))
            art.append(i)
        else:
            basis.append(n + i)
        rows.append(row + slack + [rhs])
    nart = len(art)
    # insert artificial columns before rhs
    for idx, i in enumerate(art):
        for r in range(m):
            rows[r].insert(n + m + idx, F(1) if r == i else F(0))
    N = n + m + nart

    def pivot(rows, basis, obj):
        # obj: reduced costs to maximise, length N; returns status
        while True:
            enter = None
            for j in range(N):
                if j not in basis and obj[j] > 0:
                    enter = j
                    break
            if enter is None:
                return "optimal"
            leave = None
            best_ratio = None
            for i in range(m):
                if rows[i][enter] > 0:
                    ratio = rows[i][N] / rows[i][enter]
                    if (best_ratio is None or ratio < best_ratio
                            or (ratio == best_ratio and basis[i] < basis[leave])):
                        best_ratio = ratio
                        leave = i
            if leave is None:
                return "unbounded"
            piv = rows[leave][enter]
            rows[leave] = [v / piv for v in rows[leave]]
            for i in range(m):
                if i != leave and rows[i][enter] != 0:
                    f = rows[i][enter]
                    rows[i] = [a - f * bb for a, bb in zip(rows[i], rows[leave])]
            if obj[enter] != 0:
                f = obj[enter]
                for j in range(N):
                    obj[j] -= f * rows[leave][j]
            basis[leave] = enter

    if nart:
        obj = [F(0)] * N
        for idx in range(nart):
            obj[n + m + idx] = F(-1)
        # make reduced costs zero for basic artificials
        for i in range(m):
            if basis[i] >= n + m:
                for j in range(N):
                    obj[j] += rows[i][j]
        if pivot(rows, basis, obj) != "optimal":
            return None
        # phase-1 value = -sum artificial; check feasibility
        x = [F(0)] * N
        for i in range(m):
            x[basis[i]] = rows[i][N]
        if sum(x[n + m + idx] for idx in range(nart)) > 0:
            return None
        # drive artificials out of basis
        for i in range(m):
            if basis[i] >= n + m:
                for j in range(n + m):
                    if rows[i][j] != 0:
                        piv = rows[i][j]
                        rows[i] = [v / piv for v in rows[i]]
                        for r in range(m):
                            if r != i and rows[r][j] != 0:
                                f = rows[r][j]
                                rows[r] = [a - f * bb for a, bb in zip(rows[r], rows[i])]
                        basis[i] = j
                        break
    obj = [F(v) for v in c] + [F(0)] * (m + nart)
    for i in range(m):
        if basis[i] < n and obj[basis[i]] != 0:
            f = obj[basis[i]]
            for j in range(N):
                obj[j] -= f * rows[i][j]
    # forbid artificials re-entering
    for idx in range(nart):
        obj[n + m + idx] = F(-10 ** 9)
    if pivot(rows, basis, obj) != "optimal":
        return None
    x = [F(0)] * N
    for i in range(m):
        x[basis[i]] = rows[i][N]
    return sum(F(c[j]) * x[j] for j in range(n)), tuple(x[:n])
