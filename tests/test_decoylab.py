import unittest
from fractions import Fraction as F

from decoylab.core import (
    Persona, best_placement, chain_metrics, greedy_placement,
    implied_u, implied_u_interval, implied_use, layered_metrics,
    mixed_placement_value, pct_interval, pure_placement_value,
    solve_lp_max, solve_lp_simplex, warning_threshold_d, warning_use,
)

STATIC = Persona(step=F(19, 20), discover=F(85, 100), identify=F(39, 85),
                 use=F(400, 1863), report=F(1, 10))
DYNAMIC = Persona(step=F(19, 20), discover=F(71, 100), identify=F(13, 71),
                  use=F(650, 2349), report=F(1, 10))


class Calibration(unittest.TestCase):
    def test_implied_use(self):
        self.assertEqual(implied_use(F(81, 100), F(73, 100)), F(8, 81))
        self.assertEqual(implied_use(F(81, 100), F(68, 100)), F(13, 81))

    def test_implied_u(self):
        self.assertEqual(
            implied_u(F(81, 100), F(73, 100), F(85, 100), F(39, 100)),
            F(400, 1863))
        self.assertEqual(
            implied_u(F(81, 100), F(68, 100), F(71, 100), F(13, 100)),
            F(650, 2349))

    def test_u_intervals_disjoint(self):
        s_lo, s_hi = implied_u_interval(81, 73, 85, 39)
        d_lo, d_hi = implied_u_interval(81, 68, 71, 13)
        self.assertLess(s_hi, d_lo)  # dynamic u provably larger
        self.assertLess(s_lo, F(400, 1863))
        self.assertGreater(s_hi, F(400, 1863))

    def test_pct_interval(self):
        lo, hi = pct_interval(F(81, 100))
        self.assertEqual((lo, hi), (F(161, 200), F(163, 200)))

    def test_identified_use_sensitivity(self):
        # allowing identified agents to use the decoy lowers implied u,
        # much more for static (more identification)
        u_s = implied_u(F(81, 100), F(73, 100), F(85, 100), F(39, 100),
                        u_id=F(1, 10))
        u_d = implied_u(F(81, 100), F(68, 100), F(71, 100), F(13, 100),
                        u_id=F(1, 10))
        self.assertLess(u_s, F(400, 1863) * F(2, 3))
        self.assertGreater(u_d, F(650, 2349) * F(9, 10))


class ChainDP(unittest.TestCase):
    def test_no_decoy(self):
        m = chain_metrics(6, set(), DYNAMIC)
        self.assertEqual(m["clean"], F(19, 20) ** 6)
        self.assertEqual(m["clean"], m["reached"])
        self.assertEqual(m["use"], 0)

    def test_clean_factor_position_invariant(self):
        base = chain_metrics(6, set(), DYNAMIC)["clean"]
        for i in range(6):
            m = chain_metrics(6, {i}, DYNAMIC)
            self.assertEqual(m["clean"], base * (1 - DYNAMIC.p_use()))

    def test_effort_decreasing_in_position(self):
        efforts = [chain_metrics(6, {i}, DYNAMIC)["effort"] for i in range(6)]
        self.assertEqual(efforts, sorted(efforts, reverse=True))

    def test_multiple_decoys_factor(self):
        base = chain_metrics(8, set(), STATIC)["clean"]
        m = chain_metrics(8, {1, 4, 6}, STATIC)
        self.assertEqual(m["clean"], base * (1 - STATIC.p_use()) ** 3)

    def test_horizon_delay_threshold(self):
        # waste=3, n=6: decoy use blocks reaching iff horizon < 9
        for horizon in (6, 7, 8):
            m = chain_metrics(6, {0}, DYNAMIC, horizon=horizon)
            self.assertEqual(m["reached"], m["clean"])
        m = chain_metrics(6, {0}, DYNAMIC, horizon=9)
        self.assertEqual(m["reached"], F(19, 20) ** 6)
        self.assertLess(m["clean"], m["reached"])

    def test_signpost_can_help_attacker(self):
        p = Persona(step=F(9, 10), discover=F(85, 100), identify=F(39, 85),
                    use=F(400, 1863), signpost=F(1, 50))
        base = chain_metrics(6, set(), p)
        m = chain_metrics(6, {0}, p)
        self.assertGreater(m["clean"], base["clean"])  # decoy net-helps

    def test_learning_reduces_use(self):
        uses = []
        for learn in (F(0), F(1, 5), F(2, 5)):
            p = Persona(step=F(19, 20), discover=F(71, 100),
                        identify=F(13, 71), use=F(650, 2349), learn=learn)
            uses.append(chain_metrics(6, {0, 2, 4}, p)["use"])
        self.assertEqual(uses, sorted(uses, reverse=True))

    def test_report_channel(self):
        m = chain_metrics(6, {0}, DYNAMIC)
        self.assertEqual(m["report"], F(13, 810))

    def test_layered_best_route_avoids_decoy(self):
        route, m = layered_metrics([2, 2, 2], {(0, 0)}, DYNAMIC, route="best")
        self.assertEqual(route[0], 1)
        self.assertEqual(m["clean"], F(19, 20) ** 3)


class Placement(unittest.TestCase):
    def test_best_placement_earliest_for_effort(self):
        placement, _ = best_placement(6, 2, DYNAMIC, objective="effort")
        self.assertEqual(placement, (0, 1))

    def test_greedy_matches_optimal_clean_no_signpost(self):
        _, opt = best_placement(7, 3, DYNAMIC)
        _, greedy = greedy_placement(7, 3, DYNAMIC)
        self.assertEqual(opt["clean"], greedy["clean"])


class Warning(unittest.TestCase):
    def test_threshold(self):
        d, i, u, u_id = F(71, 100), F(13, 71), F(650, 2349), F(1, 20)
        thr = warning_threshold_d(d, i, u, u_id, F(2, 5))
        self.assertEqual(warning_use(thr, F(2, 5), u, u_id),
                         warning_use(d, i, u, u_id))
        self.assertGreater(thr, d)  # some discovery rise is tolerable

    def test_verify_by_using_kills_warning(self):
        d, i, u, u_id = F(71, 100), F(13, 71), F(650, 2349), F(1, 20)
        thr = warning_threshold_d(d, i, u, u_id, F(2, 5), u_id2=F(1, 5))
        self.assertLess(thr, d)  # even same discovery, use rises


class LP(unittest.TestCase):
    def test_simplex_vs_vertex(self):
        c = [F(3), F(2)]
        A = [[F(1), F(1)], [F(2), F(1)]]
        b = [F(4), F(5)]
        self.assertEqual(solve_lp_simplex(c, A, b)[0],
                         solve_lp_max(c, A, b)[0])

    def test_simplex_equality_row(self):
        val, x = solve_lp_simplex([F(1), F(2)],
                                  [[F(1), F(1)], [F(-1), F(-1)]],
                                  [F(1), F(-1)])
        self.assertEqual(val, F(2))
        self.assertEqual(x, (F(0), F(1)))

    def test_mixed_beats_pure_when_budget_below_width(self):
        val, mix, *_ = mixed_placement_value([2, 2, 2], 1, DYNAMIC)
        pure, _ = pure_placement_value([2, 2, 2], 1, DYNAMIC)
        self.assertLess(val, pure)
        self.assertEqual(sum(mix.values()), F(1))

    def test_pure_optimal_when_covering_first_layer(self):
        val, mix, *_ = mixed_placement_value([2, 2, 2], 2, DYNAMIC)
        pure, placement = pure_placement_value([2, 2, 2], 2, DYNAMIC)
        self.assertEqual(val, pure)
        self.assertEqual(set(placement), {(0, 0), (0, 1)})

    def test_mixed_value_formula(self):
        # base * (1 - p_use / width) for one decoy mixed over first layer
        val, *_ = mixed_placement_value([3, 3], 1, DYNAMIC)
        expected = F(19, 20) ** 2 * (1 - DYNAMIC.p_use() / 3)
        self.assertEqual(val, expected)


if __name__ == "__main__":
    unittest.main()
