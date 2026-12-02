import unittest, itertools
from planning import search, htn, csp, mdp, mcts, validate, budgets
from planning.domain import OPTIONS, best_total
from foundations.dag import topo_order

class Deterministic(unittest.TestCase):
    def setUp(self): self.acts = search.build_actions()
    def test_totals(self):
        self.assertEqual([best_total(c) for c in ("F1", "F2", "F3", "F4")], [255, None, 460, 355])
        self.assertEqual(best_total("F2", constrained=False), 140)
    def test_greedy_is_myopic(self):
        p, g = search.greedy_myopic(self.acts); self.assertEqual((p[0], g), ("choose(F3)", 460))
    def test_astar_optimal_and_fewer_expansions(self):
        p0, g0, n0 = search.best_first(self.acts, search.h_zero)
        p1, g1, n1 = search.best_first(self.acts, search.make_h_delay())
        self.assertEqual(g0, 255); self.assertEqual(g1, 255); self.assertLess(n1, n0)
    def test_heuristic_admissible_everywhere(self):
        h = search.make_h_delay(); seen = {search.START}; stack = [search.START]
        while stack:
            s = stack.pop()
            self.assertLessEqual(h(s), search.exact_cost_to_go(self.acts, s) + 1e-9, s)
            for a, t in search.successors(s, self.acts):
                if t not in seen: seen.add(t); stack.append(t)
        self.assertGreater(len(seen), 10)
    def test_beam_width(self):
        self.assertEqual(search.beam(self.acts, 1)[1], 460); self.assertEqual(search.beam(self.acts, 2)[1], 255)
    def test_constraints_matter(self):
        p, g, _ = search.best_first(search.build_actions(False), search.make_h_delay(False))
        self.assertEqual((p[0], g), ("choose(F2)", 140))

class HTNandCSP(unittest.TestCase):
    def test_htn_plan_and_dag(self):
        steps, trace = htn.plan(); self.assertEqual(steps[0][1], "F1")
        deps = htn.to_dag(steps); topo_order(deps)
    def test_htn_backtracks(self):
        steps, trace = htn.plan({"available": {"F1": False}}); self.assertEqual(steps[0][1], "F4")
        self.assertIn("approval", [s[0] for s in steps])
        steps, _ = htn.plan({"available": {"F1": False}, "approval_denied": True}); self.assertEqual(steps[0][1], "F3")
    def test_csp_matches_bruteforce(self):
        a, c, nodes, _ = csp.solve()
        brute = min(csp.cost(dict(zip(csp.VARS, v))) for v in itertools.product(*csp.domains().values())
                    if csp.consistent(dict(zip(csp.VARS, v))))
        self.assertEqual(c, brute); self.assertEqual(a["flight"], "F1")

class Stochastic(unittest.TestCase):
    def test_value_iteration(self):
        V, pol, sweeps = mdp.value_iteration(mdp.build_mdp(0.45))
        self.assertAlmostEqual(V["start"], 365.5); self.assertEqual(pol["start"], "book_F4")
        V, pol, _ = mdp.value_iteration(mdp.build_mdp(0.5)); self.assertEqual(pol["start"], "try_F1")
    def test_breakeven(self):
        p = mdp.breakeven_p1(); self.assertAlmostEqual(p, 94.5 / 205)
        q = mdp.q_values(mdp.build_mdp(p), mdp.value_iteration(mdp.build_mdp(p))[0])
        self.assertAlmostEqual(q["try_F1"], q["book_F4"])
    def test_bayes_and_voi(self):
        p_yes, py, pn = mdp.posterior(0.45)
        self.assertAlmostEqual(p_yes, 0.57); self.assertAlmostEqual(py, 0.405 / 0.57); self.assertAlmostEqual(pn, 0.045 / 0.43)
        self.assertAlmostEqual(mdp.evpi(0.45)[0], 49.725)
        g = mdp.evsi(0.45)[0]; self.assertAlmostEqual(g, 29.16, places=6); self.assertLess(g, mdp.evpi(0.45)[0])
        self.assertGreaterEqual(g, 0)
    def test_voi_never_negative(self):
        for i in range(1, 100):
            self.assertGreaterEqual(mdp.evsi(i / 100)[0], -1e-9)
    def test_mcts_agrees(self):
        best, q, counts, sub = mcts.uct(0.45, iterations=20000, seed=11)
        self.assertEqual(best, "query"); self.assertEqual(sub, {True: "try_F1", False: "book_F4"})
        self.assertAlmostEqual(q["query"], 337.34, delta=3)

class Validation(unittest.TestCase):
    def test_findings(self):
        bad = {"flight": "F4", "comp": "meal", "steps": {"search": [], "hold": ["search"], "ticket": ["hold"],
               "approval": ["ticket"], "notify": ["ticket"], "verify_effects": ["notify"]}}
        self.assertEqual(validate.validate(bad), ["ordering: ticket does not depend on approval"])
        good = {"flight": "F1", "comp": "meal", "steps": {"search": [], "hold": ["search"], "ticket": ["hold"],
                "notify": ["ticket"], "verify_effects": ["notify"]}}
        self.assertEqual(validate.validate(good), [])
        self.assertTrue(any("cycle" in f for f in validate.validate({"flight": "F1", "comp": "meal", "steps": {"a": ["b"], "b": ["a"]}})))
    def test_repair(self):
        p, g, _ = validate.repair(("F1",)); self.assertEqual((p[0], g), ("choose(F4)", 355))

class Budgets(unittest.TestCase):
    def test_chain(self):
        self.assertAlmostEqual(budgets.chain_success(0.98, 20), 0.6676, places=4)
        self.assertEqual(budgets.steps_for_target(0.99, 0.9), 10)
        self.assertGreaterEqual(0.99 ** 10, 0.9); self.assertLess(0.99 ** 11, 0.9)
        self.assertAlmostEqual(budgets.chain_success_with_checks(0.98, 20, 0.8, 0.9), 0.9944 ** 20)
    def test_majority_and_k(self):
        self.assertAlmostEqual(budgets.majority_accuracy(0.7, 3), 0.784)
        self.assertEqual(budgets.choose_k(0.7, 10, 0.2), 5)
        self.assertAlmostEqual(budgets.majority_accuracy(0.5, 9), 0.5)
    def test_thresholds(self):
        self.assertAlmostEqual(budgets.act_threshold(400, 6), 0.985)
        self.assertTrue(budgets.should_clarify(0.9, 0.99, 400, 5)); self.assertFalse(budgets.should_clarify(0.99, 0.995, 400, 5))
    def test_ece(self):
        self.assertAlmostEqual(budgets.ece([0.9] * 10, [1] * 9 + [0]), 0.0)
        self.assertAlmostEqual(budgets.ece([0.9] * 10, [1] * 6 + [0] * 4), 0.3)

if __name__ == "__main__": unittest.main()
