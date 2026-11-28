import os, random, sys, unittest
from fractions import Fraction
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import mathengine as m
import topics as T


class Generators(unittest.TestCase):
    def test_generated_answers_match_solver(self):
        for tid in T.GENERATORS:
            for seed in range(300):
                act = T.make_activity(tid, random.Random(seed))
                res = m.solve(tid, act["inputs"])
                self.assertEqual(res["topic"], tid, (tid, act))
                self.assertTrue(res["steps"])
                exp = [Fraction(v) for v in act["answer"]["values"]]
                got = [Fraction(v) for v in res["values"]]
                if act["answer"]["kind"] == "set":
                    self.assertEqual(set(exp), set(got), (tid, act, res["answer"]))
                elif act["answer"]["kind"] == "pair":
                    self.assertEqual(exp, got, (tid, act))
                else:
                    self.assertIn(exp[0], got, (tid, act))

    def test_three_distinct(self):
        for tid in T.GENERATORS:
            acts = T.make_activities(tid, 3, random.Random(1))
            self.assertEqual(len({a["question"] for a in acts}), 3)


class Cases(unittest.TestCase):
    def test_joao(self):
        r = m.solve(None, {"text": "3x*x-27=0"})
        self.assertEqual(r["topic"], "eq2_c")
        self.assertEqual(set(r["values"]), {"3", "-3"})
        r = m.solve(None, {"text": "3x² − 27 = 0"})
        self.assertEqual(set(r["values"]), {"3", "-3"})

    def test_equations(self):
        cases = {
            "2x+3=11": ["4"], "2(x+1)=3x-4": ["6"], "x/2 + 1 = 4": ["6"], "3x+1=3x+1": None,
            "x^2-5x+6=0": ["2", "3"], "x^2+2x+1=0": ["-1"], "x^2+1=0": [],
            "2x²-3x-5=0": ["-1", "5/2"], "x²=7x": ["0", "7"], "x*x=0": ["0"],
            "x² + 2x = x² + 4": ["2"], "-x = 3": ["-3"], "0,5x = 2": ["4"], "2y+1=9": ["4"],
            "x^2 = 2": None, "3 = 5 + x - x": [],
        }
        for text, exp in cases.items():
            r = m.solve(None, {"text": text})
            if exp is None:
                self.assertIsNone(r["values"], text)
            else:
                self.assertEqual(sorted(r["values"], key=Fraction), sorted(exp, key=Fraction), text)

    def test_systems(self):
        r = m.solve(None, {"text": "x+y=10; x-y=2"}); self.assertEqual(r["values"], ["6", "4"])
        r = m.solve(None, {"text": "2x+3y=12\nx-y=1"}); self.assertEqual(r["values"], ["3", "2"])
        r = m.solve(None, {"text": "x=3; y=2"}); self.assertEqual(r["values"], ["3", "2"])
        r = m.solve(None, {"text": "x/2+y=4; x-y=-1"}); self.assertEqual(r["values"], ["2", "3"])
        r = m.solve(None, {"text": "x+y=1; 2x+2y=5"}); self.assertEqual(r["values"], [])

    def test_arith(self):
        self.assertEqual(m.solve(None, {"text": "1/2 + 3/4"})["values"], ["5/4"])
        self.assertEqual(m.solve(None, {"text": "2/3 ÷ 4/9"})["values"], ["3/2"])
        self.assertEqual(m.solve(None, {"text": "3/4 × 8/9"})["values"], ["2/3"])
        self.assertEqual(m.solve(None, {"text": "20% de 150"})["values"], ["30"])
        self.assertEqual(m.solve(None, {"text": "Quanto é 12,5% de 80?"})["values"], ["10"])
        self.assertEqual(m.solve(None, {"text": "aumento de 10% em 80"})["values"], ["88"])
        self.assertEqual(m.solve("rule3", {"a": "4", "b": "6", "c": "3", "mode": "inversa"})["values"], ["8"])
        self.assertEqual(m.solve("mmcmdc", {"numbers": "8, 12, 20"})["values"], ["4", "120"])

    def test_errors(self):
        for bad in ["", "abc", "2x+", "x=", "x^9=1", "x+y=2", "(x+1=2", "3x²−1", "1/0 + 1/2", "2 3 = x", "x/x = 1", "x$=2"]:
            with self.assertRaises(m.MathError, msg=bad):
                m.solve(None, {"text": bad})
        with self.assertRaises(m.MathError):
            m.solve("rule3", {"a": "0", "b": "1", "c": "1", "mode": "direta"})
        with self.assertRaises(m.MathError):
            m.solve("mmcmdc", {"numbers": "1"})


class Answers(unittest.TestCase):
    def ok(self, spec, text): return m.check_answer(spec, text)["ok"]

    def test_set(self):
        s = {"kind": "set", "values": ["3", "-3"]}
        for t in ["3, -3", "-3;3", "x = 3 ou x = -3", "x₁ = 3 e x₂ = −3", "S = {3, -3}", "3 ou −3", "{−3, 3}"]:
            self.assertTrue(self.ok(s, t), t)
        for t in ["3", "3, 4", "-3, 3, 5"]:
            self.assertFalse(self.ok(s, t), t)
        self.assertFalse(m.check_answer(s, "banana")["countable"])
        s1 = {"kind": "set", "values": ["5/2"]}
        for t in ["2,5", "5/2", "2.5", "x = 2,5"]:
            self.assertTrue(self.ok(s1, t), t)
        self.assertTrue(self.ok({"kind": "set", "values": ["-1"]}, "-1, -1"))

    def test_num_pair(self):
        n = {"kind": "num", "values": ["5/4"]}
        for t in ["5/4", "1,25", "1.25"]: self.assertTrue(self.ok(n, t), t)
        self.assertFalse(self.ok(n, "1"))
        p = {"kind": "pair", "values": ["4", "3"]}
        for t in ["x=4, y=3", "y=3 e x=4", "4, 3", "4;3"]: self.assertTrue(self.ok(p, t), t)
        for t in ["3, 4", "4"]: self.assertFalse(self.ok(p, t), t)
        self.assertTrue(self.ok({"kind": "pair", "values": ["-2", "5"]}, "x = −2 ; y = 5"))


if __name__ == "__main__":
    unittest.main()
