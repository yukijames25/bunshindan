"""診断の計算のテスト（通信なし）。

logic.js と Python（scripts/diagnosis.py）が、たくさんの答え方で同じ傾向・同じタイプになることを確かめる。
"""
import json
import pathlib
import shutil
import subprocess
import sys
import unittest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from diagnosis import W, WEIGHTS, counts, load, tally, type_key  # noqa: E402

QDATA = load("questions.json")
QUESTIONS = QDATA["questions"]
N_AXES = len(QDATA["axes"])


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


class TallyTest(unittest.TestCase):
    def test_extreme_answers(self):
        # 全部まんなかなら傾向は全部0、全部「左にとても近い」なら左の答えの向きの合計
        s, c = tally(QUESTIONS, [2] * len(QUESTIONS), N_AXES)
        self.assertEqual(s, [0] * N_AXES)
        s, c = tally(QUESTIONS, [0] * len(QUESTIONS), N_AXES)
        self.assertEqual(s, [W * sum(q["a"][0][1][i] for q in QUESTIONS) for i in range(N_AXES)])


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
const Q=require(process.argv[2]);
const P=JSON.parse(require("fs").readFileSync(0,"utf8")), out=[];
for(const picks of P){
  const t=B.tendency(B.tally(Q.questions,picks,Q.axes.length));
  out.push(t.join("/"));
}
process.stdout.write(out.join("\\n"));
"""
        res = subprocess.run(
            ["node", "-e", script, str(ROOT / "logic.js"), str(ROOT / "data" / "questions.json")],
            input=json.dumps(picks), capture_output=True, text=True, check=True,
        )
        js = res.stdout.split("\n")
        self.assertEqual(len(js), len(picks))
        c = counts(QUESTIONS, N_AXES)
        for line, p in zip(js, picks):
            s, _ = tally(QUESTIONS, p, N_AXES)
            for x, si, ci in zip(line.split("/"), s, c):
                self.assertAlmostEqual(float(x), si / (W * ci))


if __name__ == "__main__":
    unittest.main()
