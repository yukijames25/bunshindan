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


if __name__ == "__main__":
    unittest.main()
