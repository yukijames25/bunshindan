"""通信なしで確かめるテスト。python -m unittest で実行する。"""
import json
import pathlib
import sys
import unittest
import urllib.parse

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from chem import parse, side_total  # noqa: E402


def load(name):
    return json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))


ELEMENTS = load("elements.json")
MOLECULES = load("molecules.json")
REACTIONS = load("reactions.json")
SYMBOLS = {e["symbol"] for e in ELEMENTS}
IDS = {m["id"] for m in MOLECULES}
BY_ID = {m["id"]: m for m in MOLECULES}

# 周期表の元素記号（原子番号順、1〜118）。PubChem の周期表と同じ並び。
PERIODIC = (
    "H He Li Be B C N O F Ne Na Mg Al Si P S Cl Ar K Ca Sc Ti V Cr Mn Fe Co Ni Cu Zn Ga Ge As Se Br Kr "
    "Rb Sr Y Zr Nb Mo Tc Ru Rh Pd Ag Cd In Sn Sb Te I Xe Cs Ba La Ce Pr Nd Pm Sm Eu Gd Tb Dy Ho Er Tm Yb "
    "Lu Hf Ta W Re Os Ir Pt Au Hg Tl Pb Bi Po At Rn Fr Ra Ac Th Pa U Np Pu Am Cm Bk Cf Es Fm Md No Lr Rf "
    "Db Sg Bh Hs Mt Ds Rg Cn Nh Fl Mc Lv Ts Og"
).split()
NOBLE_GASES = {"He", "Ne", "Ar", "Kr", "Xe", "Rn"}

# v1 の共有リンク（?a=分子ID）に入っていた ID。消すと古いリンクが壊れる。
V1_IDS = (
    "h2o h2 o2 o3 n2 co2 he nacl nh3 ch4 ethanol acetic glucose sucrose caffeine h2o2 nahco3 caco3 vitc glu "
    "ethylene limonene vanillin bcarotene curcumin"
).split()


def all_formulas():
    out = [m["formula"] for m in MOLECULES]
    out += [f for r in REACTIONS for side in ("lhs", "rhs") for _c, f, _n in r[side]]
    return out


class ParserTest(unittest.TestCase):
    def test_parentheses(self):
        self.assertEqual(parse("Ca(HCO3)2"), {"Ca": 1, "H": 2, "C": 2, "O": 6})
        self.assertEqual(parse("CH3COONa"), {"C": 2, "H": 3, "O": 2, "Na": 1})
        self.assertEqual(parse("CO(NH2)2"), {"C": 1, "O": 1, "N": 2, "H": 4})

    def test_rejects_bad_input(self):
        for bad in ("h2o", "H2O)", "(H2O", "2H2O", "H2O!"):
            with self.assertRaises(ValueError):
                parse(bad)


class ElementTest(unittest.TestCase):
    def test_elements_are_real(self):
        for e in ELEMENTS:
            self.assertIn(e["symbol"], PERIODIC, e)
            self.assertEqual(PERIODIC.index(e["symbol"]) + 1, e["number"], e)
            self.assertTrue(e["ja"] and e["en"], e)

    def test_no_duplicate_elements(self):
        self.assertEqual(len(SYMBOLS), len(ELEMENTS))

    def test_every_atom_is_a_listed_element(self):
        for f in all_formulas():
            self.assertLessEqual(set(parse(f)), SYMBOLS, f)

    def test_every_listed_element_is_used(self):
        used = set()
        for m in MOLECULES:
            used |= set(parse(m["formula"]))
        self.assertEqual(SYMBOLS - used, set(), "分子に出てこない元素が elements.json にあります")


class MoleculeTest(unittest.TestCase):
    def test_count(self):
        self.assertGreaterEqual(len(MOLECULES), 60)

    def test_unique(self):
        self.assertEqual(len(IDS), len(MOLECULES), "分子 ID が重複しています")
        self.assertEqual(len({m["ja"] for m in MOLECULES}), len(MOLECULES), "日本語名が重複しています")
        self.assertEqual(len({m["en"] for m in MOLECULES}), len(MOLECULES), "英語名が重複しています")

    def test_v1_share_links_still_work(self):
        for mid in V1_IDS:
            self.assertIn(mid, IDS, f"v1 の共有リンク ?a={mid} が壊れます")

    def test_fields(self):
        for m in MOLECULES:
            self.assertRegex(m["id"], r"^[a-z0-9]+$", m["id"])
            self.assertTrue(m["src"].startswith("https://"), m["id"])
            self.assertTrue(m["fact"] and m["ja"] and m["en"], m["id"])
            self.assertLessEqual(len(m["fact"]), 50, f"{m['id']}: 豆知識は短く")
            parse(m["formula"])
            # PubChem の番号と構造（scripts/fetch_pubchem.py が入れ、verify_pubchem.py が確かめる）
            self.assertIsInstance(m["cid"], int, m["id"])
            self.assertTrue(m["smiles"], m["id"])

    def test_unique_cid(self):
        self.assertEqual(len({m["cid"] for m in MOLECULES}), len(MOLECULES), "同じ PubChem CID の分子が2つあります")

    def test_noble_flag(self):
        for m in MOLECULES:
            atoms = parse(m["formula"])
            is_noble = len(atoms) == 1 and next(iter(atoms)) in NOBLE_GASES
            self.assertEqual(bool(m.get("noble")), is_noble, m["id"])


class ReactionTest(unittest.TestCase):
    def test_unique_ids(self):
        self.assertEqual(len({r["id"] for r in REACTIONS}), len(REACTIONS))

    def test_one_reaction_per_pair(self):
        pairs = [frozenset(r["pair"]) for r in REACTIONS]
        self.assertEqual(len(set(pairs)), len(pairs), "同じ組み合わせの反応が2つあると、2つ目は表示されません")

    def test_reactions_are_balanced(self):
        for r in REACTIONS:
            self.assertEqual(side_total(r["lhs"]), side_total(r["rhs"]), r["id"])

    def test_coefficients(self):
        for r in REACTIONS:
            for side in ("lhs", "rhs"):
                self.assertTrue(r[side], r["id"])
                for c, f, n in r[side]:
                    self.assertIsInstance(c, int, r["id"])
                    self.assertGreaterEqual(c, 1, r["id"])
                    self.assertTrue(f and n, r["id"])

    def test_fields(self):
        for r in REACTIONS:
            self.assertTrue(r["src"].startswith("https://"), r["id"])
            self.assertTrue(r["ja"] and r["kind"] and r["note"], r["id"])

    def test_reaction_pairs_point_to_molecules(self):
        for r in REACTIONS:
            self.assertEqual(len(r["pair"]), 2, r["id"])
            lhs = {frozenset(parse(f).items()) for _c, f, _n in r["lhs"]}
            for mid in r["pair"] + ([r["needs"]] if "needs" in r else []):
                self.assertIn(mid, IDS, r["id"])
                self.assertIn(frozenset(parse(BY_ID[mid]["formula"]).items()), lhs, r["id"])

    def test_same_name_same_formula(self):
        seen = {m["en"]: parse(m["formula"]) for m in MOLECULES}
        for r in REACTIONS:
            for side in ("lhs", "rhs"):
                for _c, f, n in r[side]:
                    if n in seen:
                        self.assertEqual(seen[n], parse(f), f"{r['id']}: {n}")
                    seen.setdefault(n, parse(f))

    def test_most_molecules_have_a_partner(self):
        # 貴ガスはほとんど反応しない（画面でもそう説明する）ので数えない
        in_reaction = {mid for r in REACTIONS for mid in r["pair"]}
        targets = {m["id"] for m in MOLECULES if not m.get("noble")}
        share = len(in_reaction & targets) / len(targets)
        self.assertGreaterEqual(share, 0.75, f"反応相手のいる分子が {share:.0%} しかありません")



class SourceTest(unittest.TestCase):
    def test_sources_decode(self):
        # 画面は出典 URL を decodeURIComponent して表示する。壊れた %xx があると結果画面が止まる。
        srcs = [m["src"] for m in MOLECULES] + [r["src"] for r in REACTIONS]
        for s in srcs:
            self.assertTrue(s.startswith("https://"), s)
            self.assertNotRegex(s, r"%(?![0-9A-Fa-f]{2})", s)
            urllib.parse.unquote(s, errors="strict")


# Issue #11 で確定した16タイプの名前とひとこと（一字も変えない）。
TYPE_FIXED = {
    "++++": ("世話焼き幹事", "頼まれてないのに、もう全員の予定を聞いている人。"),
    "+++-": ("こっそり気配り屋", "いいことをしたのを隠すけど、ちょっとだけ気づいてほしい人。"),
    "++-+": ("サクサク司会者", "遊びの集まりでも、気づけば会議を始めている人。"),
    "++--": ("手伝い不要の職人", "「手伝おうか？」と言われたころには、もう終わっている人。"),
    "+-++": ("ノリで盛り上げ係", "とりあえず全員集めて、何をするかは集まってから考える人。"),
    "+-+-": ("ふらっと差し入れ屋", "気が向くと現れて、おみやげだけ置いて帰る人。"),
    "+--+": ("ズバッと突撃隊長", "考えるのは、やってからでいいと思っている人。"),
    "+---": ("思いつきソロ旅人", "行きたいと思った瞬間に、もういない人。"),
    "-+++": ("のんびり保護者", "いちばん遅く来て、いちばんみんなの心配をしている人。"),
    "-++-": ("おうちの備蓄係", "家から出ないのに、家のことは全部わかっている人。"),
    "-+-+": ("ゆるっと現実主義者", "みんなの夢の話に、笑顔で値段を聞く人。"),
    "-+--": ("静かな効率マニア", "5分を節約するために、30分調べる人。"),
    "--++": ("ふわふわ和ませ屋", "いるだけで場がゆるむのに、本人だけ気づいていない人。"),
    "--+-": ("夢見がちな聞き上手", "うんうんと聞きながら、途中から少しだけ別の世界にいる人。"),
    "---+": ("自由なツッコミ役", "予定は守らないのに、ツッコミは外さない人。"),
    "----": ("マイワールド住人", "予定がなくなった瞬間が、いちばんうれしい人。"),
}

# 人に重ねると悪口に見える分子（毒・悪臭・病気・事件などを連想させるもの）。分身には使わない。図鑑・反応・古いリンクには残す。
NOT_A_TWIN = {
    "nh3", "co", "methanol", "hcl", "naoh", "cao", "so2", "h2s", "fe2o3", "mgo", "n2o", "urea", "aspirin",
    "theobromine", "naphthalene", "no2", "benzene", "sulfur", "agno3", "formic", "butyric", "bilirubin",
    "luminol", "cholesterol", "uricacid", "vinylchloride", "ethyleneglycol", "formaldehyde", "nitroglycerin",
    "hydrazine", "toluene",
}

# 16タイプの分身（決定した組）。
TYPE_TWINS = {
    "++++": "geraniol",
    "+++-": "h2o",
    "++-+": "kr",
    "++--": "acetylene",
    "+-++": "propane",
    "+-+-": "limonene",
    "+--+": "capsaicin",
    "+---": "he",
    "-+++": "naoac",
    "-++-": "nacl",
    "-+-+": "menthol",
    "-+--": "aspartame",
    "--++": "n2",
    "--+-": "luciferin",
    "---+": "aitc",
    "----": "ar",
}


class TypesTest(unittest.TestCase):
    TYPES = load("types.json")["types"]

    def test_all_sixteen_keys(self):
        import itertools
        n = len(load("questions.json")["axes"])
        want = {"".join(c) for c in itertools.product("+-", repeat=n)}
        keys = [t["key"] for t in self.TYPES]
        self.assertEqual(len(keys), 16)
        self.assertEqual(len(set(keys)), 16)
        self.assertEqual(set(keys), want)

    def test_fields(self):
        for t in self.TYPES:
            self.assertEqual(set(t), {"key", "name", "line", "aru", "good", "bad", "mol", "nick", "ochi"}, t["key"])
            self.assertEqual(len(t["aru"]), 3, t["key"])
            for s in [t["name"], t["line"], t["good"], t["bad"], t["nick"], t["ochi"], *t["aru"]]:
                self.assertTrue(isinstance(s, str) and s.strip(), t["key"])
            self.assertEqual(len(set(t["aru"])), 3, t["key"])

    def test_names_unique(self):
        names = [t["name"] for t in self.TYPES]
        self.assertEqual(len(set(names)), len(names))

    def test_axis_order_matches_questions(self):
        # キーの i 文字目は questions.json の axes[i] の向き（+ は pos 側）。先頭の軸が行動派、2番目が実用派…
        axes = load("questions.json")["axes"]
        self.assertEqual([a["pos"] for a in axes], ["行動派", "実用派", "やさしさ担当", "みんなと派"])

    def test_twins(self):
        # 分身はタイプごとに1つ。実在する（データにある）分子で、重ならず、人に重ねると悪口に見えるものは使わない
        self.assertEqual({t["key"]: t["mol"] for t in self.TYPES}, TYPE_TWINS)
        self.assertEqual(len(set(TYPE_TWINS.values())), 16)
        self.assertEqual(len({t["nick"] for t in self.TYPES}), 16)
        self.assertLessEqual(set(TYPE_TWINS.values()), {m["id"] for m in MOLECULES})
        self.assertFalse(set(TYPE_TWINS.values()) & NOT_A_TWIN)

    def test_relations_cover_every_pair(self):
        # 4つの軸のどこが違うか（16通り）に1つずつ。どの2人にも必ず相性が出る
        import itertools
        rel = load("types.json")["relations"]
        self.assertEqual(sorted(r["diff"] for r in rel), sorted("".join(c) for c in itertools.product("=x", repeat=4)))
        self.assertEqual(len({r["name"] for r in rel}), 16)
        for r in rel:
            self.assertEqual(set(r), {"diff", "name", "aru", "tip"})
            self.assertTrue(all(v.strip() for v in r.values()), r["diff"])

    def test_rare_pairs_have_real_reactions(self):
        # レアは、出典つきの反応がある組だけ。毒のある塩素が出る「食塩と水」は盛り上げない
        rare = {frozenset(r["pair"]) for r in load("types.json")["rare"]}
        twins = set(TYPE_TWINS.values())
        real = {frozenset(r["pair"]) for r in REACTIONS if set(r["pair"]) <= twins}
        self.assertEqual(rare, real - {frozenset(("nacl", "h2o"))})
        self.assertEqual(len(rare), len(load("types.json")["rare"]))

    def test_fixed_text(self):
        got = {t["key"]: (t["name"], t["line"]) for t in self.TYPES}
        self.assertEqual(got, TYPE_FIXED)

    def test_share_text_fits_x(self):
        # X は全角を2文字、URL を23文字で数えて280まで。ひとことを省いた形（app.js の下限）は必ず収まる
        def w(s):
            return sum(2 if ord(c) > 0x10FF else 1 for c in s)
        for t in self.TYPES:
            short = f"ぶんしんだんの結果、わたしは「{t['name']}」。分身は「{t['nick']}」でした。\nわたしと混ぜたら何が起きる？\n#ぶんしんだん"
            self.assertLessEqual(w(short) + 23, 280, t["key"])


if __name__ == "__main__":
    unittest.main()
