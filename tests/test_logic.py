"""診断の計算のテスト（通信なし。numpy が必要）。

5段階・16問だと答え方は 5^16 通り（約1500億）あって全部は試せない。結果を決めるのは「軸ごとの合計」だけなので、
合計の組（約16万通り）を全部調べる。
- どの分子も、どれかの合計でいちばん近い分子になる（到達できる）
- 実際の人の答え方に近いモデル（scripts/respondents.py）で、結果が偏りすぎない
- logic.js の結果と Python（scripts/diagnosis.py）の結果が、たくさんの答え方で一致する
- 答え直したときの安定性（scripts/stability.py）が、README に書いた数字から外れていない
"""
import json
import pathlib
import shutil
import subprocess
import sys
import unittest

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import respondents  # noqa: E402
import stability  # noqa: E402
from assign_axes import assign, weighted_points  # noqa: E402
from diagnosis import W, WEIGHTS, candidates, counts, load, nearest, rank, tally, type_key  # noqa: E402

ALL_MOLECULES = load("molecules.json")
MOLECULES = candidates(ALL_MOLECULES)   # 診断の結果に出る分子だけ
QDATA = load("questions.json")
QUESTIONS = QDATA["questions"]
N_AXES = len(QDATA["axes"])
K = QDATA["scale"]
AXES = np.array([m["axes"] for m in MOLECULES]) / K


def sample_picks(n):
    """決まった並びの「でたらめな答え方」n 通り（乱数ライブラリに頼らない線形合同法）と、端の答え方。"""
    out = [[p] * len(QUESTIONS) for p in range(5)]
    x = 12345
    for _ in range(n):
        row = []
        for _q in QUESTIONS:
            x = (x * 1103515245 + 12345) & 0x7FFFFFFF
            row.append((x >> 16) % 5)
        out.append(row)
    return out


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
            # 左右の答えは、同じ軸を逆向きに動かす
            self.assertEqual([-x for x in q["a"][0][1]], q["a"][1][1], q["q"])
            self.assertNotEqual(q["a"][0][0], q["a"][1][0], q["q"])

    def test_each_axis_is_measured_equally(self):
        c = counts(QUESTIONS, N_AXES)
        self.assertGreaterEqual(min(c), 4, c)
        self.assertEqual(len(set(c)), 1, f"軸ごとの質問数がそろっていません: {c}")

    def test_answer_order_is_mixed(self):
        # どの軸も、左の答えが pos 側の質問と neg 側の質問の両方がある（左ばかり選ぶ人が片側に偏らない）
        for i in range(N_AXES):
            signs = {q["a"][0][1][i] for q in QUESTIONS if q["a"][0][1][i]}
            self.assertEqual(signs, {1, -1}, f"軸{i}")

    def test_axes_labels(self):
        for ax in QDATA["axes"]:
            self.assertTrue(ax["pos"] and ax["neg"])

    def test_weights_match_logic_js(self):
        src = (ROOT / "logic.js").read_text(encoding="utf-8")
        self.assertIn("var WEIGHTS = [2, 1, 0, -1, -2], W = 2;", src)
        self.assertEqual((WEIGHTS, W), ((2, 1, 0, -1, -2), 2))
        self.assertEqual(respondents.WEIGHTS, WEIGHTS)


class ModelTest(unittest.TestCase):
    def test_answer_probs(self):
        for z in (-3, -1, 0, 0.4, 2.5):
            p = respondents.answer_probs(z)
            self.assertAlmostEqual(sum(p), 1)
            self.assertTrue(all(x > 0 for x in p))
            # 向きを逆にすると、答えの並びも逆になる
            for a, b in zip(p, reversed(respondents.answer_probs(-z))):
                self.assertAlmostEqual(a, b)
        p = respondents.answer_probs(respondents.BETA)
        self.assertGreater(p[0] + p[1], 0.7)   # 傾向がはっきりした人は、だいたい自分の側に答える

    def test_state_weights_match_brute_force_on_a_small_quiz(self):
        # 小さい診断（4問・2軸）なら全部の答え方を数えられる。まとめて数える方法と同じになるか。
        import itertools
        qs = [{"a": [["", v], ["", [-x for x in v]]]} for v in ([1, 0], [-1, 0], [1, 1], [0, -1])]
        want = {}
        for th in itertools.product(respondents.THETAS, repeat=2):
            for picks in itertools.product(range(5), repeat=len(qs)):
                p = 1.0
                for q, k in zip(qs, picks):
                    z = respondents.BETA * sum(a * t for a, t in zip(q["a"][0][1], th))
                    p *= respondents.answer_probs(z)[k]
                s = tuple(tally(qs, picks, 2)[0])
                want[s] = want.get(s, 0.0) + p / len(respondents.THETAS) ** 2
        got = respondents.state_weights(qs, 2)
        self.assertEqual(set(got), set(want))
        for s in want:
            self.assertAlmostEqual(got[s], want[s], places=12)


class ReachTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pts, cls.w = weighted_points(QUESTIONS, N_AXES)
        order, d = nearest(cls.pts, AXES)
        cls.top = order[:, 0]
        cls.realistic = np.bincount(cls.top, weights=cls.w, minlength=len(MOLECULES))
        cls.uniform = np.bincount(cls.top, minlength=len(MOLECULES)) / len(cls.pts)
        # まったく同じ距離の分子が2つ以上ある合計（結果が答えの並びで決まる）の割合
        best = np.sort(d, axis=1)[:, :2]
        cls.tie_share = float(cls.w[np.isclose(best[:, 0], best[:, 1], atol=1e-12)].sum())

    def test_weights_cover_all_people(self):
        self.assertAlmostEqual(float(self.w.sum()), 1.0, places=9)
        self.assertGreater(len(self.pts), 100_000)

    def test_every_molecule_is_reachable(self):
        missing = [m["id"] for m, n in zip(MOLECULES, self.uniform) if n == 0]
        self.assertEqual(missing, [], "どの答え方でも出てこない分子があります")

    def test_axes_vectors_are_unique(self):
        self.assertEqual(len({tuple(m["axes"]) for m in MOLECULES}), len(MOLECULES))

    def test_axes_range(self):
        for m in MOLECULES:
            self.assertEqual(len(m["axes"]), N_AXES, m["id"])
            self.assertTrue(all(isinstance(a, int) and -K <= a <= K for a in m["axes"]), m["id"])

    def test_results_are_balanced_for_realistic_answers(self):
        # 実際の人の答え方に近いモデルで、どの分子も出やすさが均等（1/分子数）の 0.5倍〜2倍に収まる
        even = 1 / len(MOLECULES)
        top, low = float(self.realistic.max()), float(self.realistic.min())
        self.assertLess(top, 2 * even, f"1つの分子が {top:.2%} の人に出ます（均等なら {even:.2%}）")
        self.assertGreater(low, 0.5 * even, f"{low:.2%} の人にしか出ない分子があります（均等なら {even:.2%}）")

    def test_results_are_not_too_skewed_for_uniform_sums(self):
        # 目安：合計の組がどれも同じ確率だとしても、1つの分子に集中しすぎない（目印は上のモデルに合わせて置く）
        self.assertLess(float(self.uniform.max()), 6 / len(MOLECULES))

    def test_ties_are_rare(self):
        self.assertLess(self.tie_share, 0.05, f"同じ近さの分子が並ぶ人が {self.tie_share:.1%} います")

    def test_axes_are_what_assign_axes_produces(self):
        # data/molecules.json の目印は、assign_axes.py が置いたそのままのもの（手で動かしていない）
        want = assign(QUESTIONS, N_AXES, len(MOLECULES), K)
        self.assertEqual([m["axes"] for m in MOLECULES], want, "python scripts/assign_axes.py を動かしてください")


class NoResultTest(unittest.TestCase):
    """人に重ねると悪口に見える分子は、結果にも「ほかの分身候補」にも出ない。"""

    def test_hidden_molecules_never_appear(self):
        hidden = {m["id"] for m in ALL_MOLECULES if m.get("noResult")}
        self.assertTrue({"h2s", "co", "nitroglycerin", "luminol"} <= hidden)
        for p in sample_picks(300):
            self.assertFalse(hidden & set(rank(candidates(ALL_MOLECULES), QUESTIONS, p, N_AXES, K)))


class RankTest(unittest.TestCase):
    def test_extreme_answers(self):
        # 全部まんなかなら傾向は全部0、全部「左にとても近い」なら左の答えの向きの合計
        s, c = tally(QUESTIONS, [2] * len(QUESTIONS), N_AXES)
        self.assertEqual(s, [0] * N_AXES)
        s, c = tally(QUESTIONS, [0] * len(QUESTIONS), N_AXES)
        self.assertEqual(s, [W * sum(q["a"][0][1][i] for q in QUESTIONS) for i in range(N_AXES)])

    def test_rank_agrees_with_numpy_version(self):
        c = counts(QUESTIONS, N_AXES)
        for picks in sample_picks(300):
            s, _ = tally(QUESTIONS, picks, N_AXES)
            order, d = nearest([[s[i] / (W * c[i]) for i in range(N_AXES)]], AXES)
            ids = rank(MOLECULES, QUESTIONS, picks, N_AXES, K)
            best = np.sort(d[0])
            if not np.isclose(best[0], best[1], atol=1e-12):   # 同じ距離のときは並べ方が違ってよい
                self.assertEqual(ids[0], MOLECULES[order[0, 0]]["id"], picks)

    def test_same_answers_same_result(self):
        p = sample_picks(1)[-1]
        self.assertEqual(rank(MOLECULES, QUESTIONS, p, N_AXES, K), rank(MOLECULES, QUESTIONS, list(p), N_AXES, K))


class StabilityTest(unittest.TestCase):
    """README の「答え直したときの安定性」の表が、いまのデータで測った数字と同じか。"""

    @classmethod
    def setUpClass(cls):
        cls.report = stability.report()

    def test_five_levels_are_more_stable_than_two(self):
        rows = self.report["rows"]
        for rho in stability.RHOS:
            two = next(r for r in rows if r["rho"] == rho and r["levels"] == 2)
            five = next(r for r in rows if r["rho"] == rho and r["levels"] == 5 and r["molecules"] == two["molecules"])
            for key in ("same_top1", "retest_in_top3", "same_4_axis_labels"):
                self.assertGreater(five[key], two[key], f"RHO={rho} {key}")
            self.assertLess(five["mean_axis_shift"], two["mean_axis_shift"], f"RHO={rho}")

    def test_readme_numbers_are_current(self):
        readme = (ROOT / "README.md").read_text(encoding="utf-8")
        for r in self.report["rows"]:
            line = f"| {r['rho']} | {r['label']} | {r['same_top1']:.1%} | {r['retest_in_top3']:.1%} | {r['same_4_axis_labels']:.1%} | {r['mean_axis_shift']:.2f} |"
            self.assertTrue(line in readme, f"README にこの行がありません（python scripts/stability.py の表を貼り直してください）: {line}")


def tie_cases():
    """各軸について、先に動かす2問が打ち消し合う回答（合計0）と、タイプのその軸の期待値を返す。"""
    cases = []
    for i in range(N_AXES):
        a, b = [qi for qi, q in enumerate(QUESTIONS) if q["a"][0][1][i]][:2]
        xa, xb = QUESTIONS[a]["a"][0][1][i], QUESTIONS[b]["a"][0][1][i]
        for pa in (0, 4):
            wa = WEIGHTS[pa] * xa
            pb = next(p for p in range(5) if WEIGHTS[p] * xb == -wa)
            picks = [2] * len(QUESTIONS)
            picks[a], picks[b] = pa, pb
            s, _ = tally(QUESTIONS, picks, N_AXES)
            assert s[i] == 0
            cases.append((picks, i, "+" if wa > 0 else "-"))
    return cases


class TypeKeyTest(unittest.TestCase):
    def test_all_middle_is_plus(self):
        self.assertEqual(type_key(QUESTIONS, [2] * len(QUESTIONS), N_AXES), "+" * N_AXES)

    def test_sign_of_sum(self):
        for p in sample_picks(300):
            s, _ = tally(QUESTIONS, p, N_AXES)
            key = type_key(QUESTIONS, p, N_AXES)
            self.assertEqual(len(key), N_AXES)
            for k, si in zip(key, s):
                if si:
                    self.assertEqual(k, "+" if si > 0 else "-", p)

    def test_zero_sum_follows_first_non_middle_answer(self):
        for picks, i, want in tie_cases():
            self.assertEqual(type_key(QUESTIONS, picks, N_AXES)[i], want, (picks, i))

    def test_same_answers_same_key(self):
        for p in sample_picks(200):
            self.assertEqual(type_key(QUESTIONS, p, N_AXES), type_key(QUESTIONS, list(p), N_AXES))

    def test_all_16_types_reachable(self):
        keys = {type_key(QUESTIONS, p, N_AXES) for p in sample_picks(3000)}
        self.assertEqual(len(keys), 2 ** N_AXES)


@unittest.skipUnless(shutil.which("node"), "node がないので logic.js との突き合わせを省略")
class NodeTypeKeyTest(unittest.TestCase):
    def test_type_key_js_matches_python(self):
        picks = sample_picks(20000) + [c[0] for c in tie_cases()] + [[2] * len(QUESTIONS)]
        script = """
const B=require(process.argv[1]);
const Q=require(process.argv[2]);
const P=JSON.parse(require("fs").readFileSync(0,"utf8"));
process.stdout.write(P.map(p=>B.typeKey(Q.questions,p,Q.axes.length)).join("\\n"));
"""
        res = subprocess.run(
            ["node", "-e", script, str(ROOT / "logic.js"), str(ROOT / "data" / "questions.json")],
            input=json.dumps(picks), capture_output=True, text=True, check=True,
        )
        js = res.stdout.split("\n")
        self.assertEqual(len(js), len(picks))
        for line, p in zip(js, picks):
            self.assertEqual(line, type_key(QUESTIONS, p, N_AXES), p)


@unittest.skipUnless(shutil.which("node"), "node がないので logic.js との突き合わせを省略")
class NodeAgreementTest(unittest.TestCase):
    def test_logic_js_matches_python(self):
        picks = sample_picks(20000)
        script = """
const B=require(process.argv[1]);
const M=require(process.argv[2]), Q=require(process.argv[3]);
const P=JSON.parse(require("fs").readFileSync(0,"utf8")), out=[];
for(const picks of P){
  const r=B.rank(B.candidates(M),Q.questions,picks,Q.axes.length,Q.scale);
  const t=B.tendency(B.tally(Q.questions,picks,Q.axes.length));
  out.push(r[0].m.id+","+r[1].m.id+","+r[2].m.id+","+r[0].sim+","+t.join("/"));
}
process.stdout.write(out.join("\\n"));
"""
        res = subprocess.run(
            ["node", "-e", script, str(ROOT / "logic.js"), str(ROOT / "data" / "molecules.json"), str(ROOT / "data" / "questions.json")],
            input=json.dumps(picks), capture_output=True, text=True, check=True,
        )
        js = res.stdout.split("\n")
        self.assertEqual(len(js), len(picks))
        c = counts(QUESTIONS, N_AXES)
        for line, p in zip(js, picks):
            a, b, cc, _sim, tend = line.split(",")
            self.assertEqual([a, b, cc], rank(MOLECULES, QUESTIONS, p, N_AXES, K)[:3], p)
            s, _ = tally(QUESTIONS, p, N_AXES)
            for x, si, ci in zip(tend.split("/"), s, c):
                self.assertAlmostEqual(float(x), si / (W * ci))


if __name__ == "__main__":
    unittest.main()
