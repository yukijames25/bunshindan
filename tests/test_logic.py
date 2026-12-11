"""診断の計算のテスト（通信なし）。

logic.js と同じ計算を Python で書き、
- 全回答パターン（2^質問数）で、どの分子も1回以上は結果になること
- 実際の人の答え方に近いモデル（scripts/respondents.py）で、結果が偏りすぎないこと
- Node があれば、logic.js の結果と Python の結果が全パターンで一致すること
を確かめる。
"""
import itertools
import json
import math
import pathlib
import shutil
import subprocess
import sys
import unittest
from collections import Counter

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from respondents import pattern_weights  # noqa: E402


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


MOLECULES = load("molecules.json")
QDATA = load("questions.json")
QUESTIONS = QDATA["questions"]
N_AXES = len(QDATA["axes"])
K = QDATA["scale"]


def tally(vectors):
    s, c = [0] * N_AXES, [0] * N_AXES
    for v in vectors:
        for i, x in enumerate(v):
            if x:
                s[i] += x
                c[i] += 1
    return s, c


def rank(picks):
    vectors = [QUESTIONS[i]["a"][p][1] for i, p in enumerate(picks)]
    s, c = tally(vectors)
    L = 1
    for n in c:
        n = n or 1
        L = L // math.gcd(L, n) * n
    h = 0
    for p in picks:
        h = (h * 2 + (1 if p else 0)) & 0xFFFFFFFF  # logic.js と同じく 32 ビットに収める
    rows = []
    for i, m in enumerate(MOLECULES):
        d = 0
        for a, (si, ci) in enumerate(zip(s, c)):
            ci = ci or 1
            x = m["axes"][a] * L - si * (L // ci) * K
            d += x * x
        key = ((h ^ (i + 1)) * 2654435761) & 0xFFFFFFFF
        rows.append((d, key, m["id"]))
    rows.sort()
    return [r[2] for r in rows]


def all_picks():
    return itertools.product((0, 1), repeat=len(QUESTIONS))


class QuestionTest(unittest.TestCase):
    def test_shape(self):
        self.assertGreaterEqual(len(QUESTIONS), 15)
        for q in QUESTIONS:
            self.assertTrue(q["q"])
            self.assertEqual(len(q["a"]), 2, q["q"])
            for text, vec in q["a"]:
                self.assertTrue(text)
                self.assertEqual(len(vec), N_AXES, q["q"])
                self.assertTrue(all(x in (-1, 0, 1) for x in vec), q["q"])
            # 2つの答えは、同じ軸を逆向きに動かす
            self.assertEqual([-x for x in q["a"][0][1]], q["a"][1][1], q["q"])

    def test_each_axis_is_measured_enough(self):
        counts = [sum(1 for q in QUESTIONS if q["a"][0][1][i]) for i in range(N_AXES)]
        for i, n in enumerate(counts):
            self.assertGreaterEqual(n, 4, f"軸{i}を動かす質問が{n}問しかない")
            # 奇数なら、その軸の傾向がちょうど0（どちらでもない）にならない
            self.assertEqual(n % 2, 1, f"軸{i}を動かす質問の数が偶数")

    def test_axes_labels(self):
        for ax in QDATA["axes"]:
            self.assertTrue(ax["pos"] and ax["neg"])


class ReachTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tops = [rank(p)[0] for p in all_picks()]
        cls.results = Counter(tops)
        cls.realistic = Counter()
        for top, w in zip(tops, pattern_weights(QUESTIONS, N_AXES)):
            cls.realistic[top] += w

    def test_every_molecule_is_reachable(self):
        missing = [m["id"] for m in MOLECULES if m["id"] not in self.results]
        self.assertEqual(missing, [], "どの答え方でも出てこない分子があります")

    def test_axes_vectors_are_unique(self):
        seen = Counter(tuple(m["axes"]) for m in MOLECULES)
        self.assertEqual([k for k, v in seen.items() if v > 1], [])

    def test_results_are_balanced_for_realistic_answers(self):
        # 実際の人の答え方に近いモデルで、どの分子も出やすさが均等（1/65 ≒ 1.5%）から離れすぎない
        total = sum(self.realistic.values())
        share = {k: v / total for k, v in self.realistic.items()}
        top = max(share.values())
        low = min(share.get(m["id"], 0.0) for m in MOLECULES)
        self.assertLess(top, 0.03, f"1つの分子が {top:.1%} の人に出ます")
        self.assertGreater(low, 0.005, f"{low:.2%} の人にしか出ない分子があります")

    def test_results_are_not_too_skewed_for_uniform_answers(self):
        # 目安：どの答え方も同じ確率だとしても、1つの分子に集中しすぎない（目印は上のモデルに合わせて置く）
        top = max(self.results.values()) / sum(self.results.values())
        self.assertLess(top, 0.06, f"1つの分子が {top:.1%} の答え方で出ます")

    def test_axes_range(self):
        for m in MOLECULES:
            self.assertEqual(len(m["axes"]), N_AXES, m["id"])
            self.assertTrue(all(isinstance(a, int) and -K <= a <= K for a in m["axes"]), m["id"])


@unittest.skipUnless(shutil.which("node"), "node がないので logic.js との突き合わせを省略")
class NodeAgreementTest(unittest.TestCase):
    def test_logic_js_matches_python(self):
        script = """
const B=require(process.argv[1]);
const M=require(process.argv[2]), Q=require(process.argv[3]);
const n=Q.questions.length, out=[];
for(let x=0;x<(1<<n);x++){
  const picks=[];for(let i=n-1;i>=0;i--)picks.push((x>>i)&1);
  const ans=picks.map((p,i)=>Q.questions[i].a[p][1]);
  const r=B.rank(M,ans,picks,Q.axes.length,Q.scale);
  out.push(r[0].m.id+","+r[1].m.id+","+r[2].m.id);
}
process.stdout.write(out.join("\\n"));
"""
        res = subprocess.run(
            ["node", "-e", script, str(ROOT / "logic.js"), str(ROOT / "data" / "molecules.json"), str(ROOT / "data" / "questions.json")],
            capture_output=True, text=True, check=True,
        )
        js = res.stdout.split("\n")
        py = [",".join(rank(p)[:3]) for p in all_picks()]
        self.assertEqual(len(js), len(py))
        diff = [i for i, (a, b) in enumerate(zip(js, py)) if a != b]
        self.assertEqual(diff[:5], [], "logic.js と Python で順位が違う回答パターンがあります")


if __name__ == "__main__":
    unittest.main()
