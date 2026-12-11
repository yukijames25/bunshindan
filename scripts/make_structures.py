"""分子の構造の絵（img/mol/<id>.svg）を描く。

PubChem の画像は使わず、data/molecules.json の smiles（PubChem の値）から RDKit で自前に描く。
文字も線として描くので、見る人の端末のフォントに関係なく同じ絵になる。
乱数は使わないので、同じ RDKit の版なら何度描いても同じファイルになる。

使い方: pip install rdkit && python scripts/make_structures.py   （--check で、絵が足りない分子がないかだけ見る）
"""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
OUT = ROOT / "img" / "mol"
W, H = 360, 240


def draw(smiles):
    from rdkit import Chem
    from rdkit.Chem import rdDepictor
    from rdkit.Chem.Draw import rdMolDraw2D

    if smiles == "[HH]":
        # 水素分子。PubChem の書き方のままだと「HH」と1つの文字のように描かれるので、H−H と線でつないで描く
        params = Chem.SmilesParserParams()
        params.removeHs = False
        mol = Chem.MolFromSmiles("[H][H]", params)
    else:
        mol = Chem.MolFromSmiles(smiles)
    if mol is None:
        raise ValueError(f"SMILES を読めません: {smiles}")
    for a in mol.GetAtoms():
        if a.GetDegree() == 0:
            # 金属の単体（[Cu]）や塩の中の金属イオン（[Cu+2]）は、PubChem の書き方のままだと
            # 不対電子の点（Cu· や Cu2+·）がつく。どこともつながっていない原子は元素記号と電荷だけを描く
            a.SetNumRadicalElectrons(0)
    if mol.GetRingInfo().NumRings() >= 20:
        cage_coords(mol)   # C60 のようなかご形は、平面に広げると線がからまるので、立体の形を真上から見て描く
    else:
        rdDepictor.SetPreferCoordGen(False)
        rdDepictor.Compute2DCoords(mol)
    d = rdMolDraw2D.MolDraw2DSVG(W, H)
    o = d.drawOptions()
    o.clearBackground = False          # 背景は塗らない（ページ側の白い台紙に載せる）
    o.bondLineWidth = 2
    o.padding = 0.08
    # 小さい分子ほど大きく描く（図鑑の小さな絵でも「Na+ Cl-」などが読めるように）。
    # 大きい分子は、線の長さを決めずに枠いっぱいに収める。
    n = mol.GetNumAtoms()
    bond, font = (70, 34) if n <= 2 else (58, 26) if n <= 5 else (44, 18) if n <= 9 else (34, 14)
    o.fixedBondLength = bond
    o.minFontSize = font
    o.maxFontSize = max(font, 26)
    rdMolDraw2D.PrepareAndDrawMolecule(d, mol)
    d.FinishDrawing()
    return tidy(d.GetDrawingText())


def cage_coords(mol):
    """切頂二十面体（サッカーボール形）の頂点の座標を作り、PubChem の分子と原子のつながりが
    同じであることを確かめてから、その座標を少し傾けて平面に写す（いまは C60 だけが対象）。"""
    import itertools
    import math
    from rdkit import Chem
    from rdkit.Geometry import Point3D

    if mol.GetNumAtoms() != 60:
        raise ValueError("かご形の描き方は C60 にしか対応していません")
    phi = (1 + 5 ** 0.5) / 2
    pts = set()
    for b in ((0, 1, 3 * phi), (1, 2 + phi, 2 * phi), (phi, 2, 2 * phi + 1)):
        for k in range(3):
            v = b[k:] + b[:k]
            for sg in itertools.product((1, -1), repeat=3):
                pts.add(tuple(round(v[i] * sg[i], 6) for i in range(3)))
    pts = sorted(pts)
    g = Chem.RWMol()
    for _ in pts:
        g.AddAtom(Chem.Atom(6))
    for i in range(60):
        for j in range(i + 1, 60):
            if abs(math.dist(pts[i], pts[j]) - 2) < 1e-4:
                g.AddBond(i, j, Chem.BondType.SINGLE)
    flat = Chem.RWMol(mol)   # 結合の種類（単結合・二重結合）は見ずに、つながり方だけをくらべる
    for bd in flat.GetBonds():
        bd.SetIsAromatic(False)
        bd.SetBondType(Chem.BondType.SINGLE)
    for at in flat.GetAtoms():
        at.SetIsAromatic(False)
    match = flat.GetSubstructMatch(g)   # match[i] = 座標 i に当たる PubChem 側の原子
    if len(match) != 60:
        raise ValueError("C60 のつながりが切頂二十面体と一致しません")
    a, b = math.radians(20), math.radians(12)   # 少し傾けて、奥の線と手前の線が重ならないようにする
    conf = Chem.Conformer(60)
    for i, (x, y, z) in enumerate(pts):
        y, z = y * math.cos(a) - z * math.sin(a), y * math.sin(a) + z * math.cos(a)
        x, z = x * math.cos(b) + z * math.sin(b), -x * math.sin(b) + z * math.cos(b)
        conf.SetAtomPosition(match[i], Point3D(x, y, 0))
    conf.Set3D(False)
    mol.RemoveAllConformers()
    mol.AddConformer(conf)


def tidy(svg):
    """RDKit の出力から、要らない宣言と余分な小数を取って小さくする。"""
    svg = re.sub(r"<\?xml[^>]*\?>\s*", "", svg)
    svg = re.sub(r"<!--.*?-->\s*", "", svg, flags=re.S)
    svg = re.sub(r"\s*xmlns:(rdkit|xlink)='[^']*'", "", svg)
    svg = re.sub(r"\s*xml:space='preserve'", "", svg)
    svg = re.sub(r"\s*baseProfile='full'", "", svg)
    svg = re.sub(r"(\d+\.\d)\d+", r"\1", svg)
    svg = re.sub(r"\s*class='(bond|atom)-\d+( atom-\d+)*'", "", svg)
    svg = re.sub(r"\n(?=[A-Z] |' )", " ", svg).replace(" ' ", "' ")   # パスの中の改行をなくす
    svg = re.sub(r"\s*\n\s*", "\n", svg).strip() + "\n"
    return svg.replace("<svg ", "<svg role='img' ", 1)


def main():
    mols = json.loads((ROOT / "data" / "molecules.json").read_text(encoding="utf-8"))
    if "--check" in sys.argv:
        missing = [m["id"] for m in mols if not (OUT / f"{m['id']}.svg").exists()]
        if missing:
            sys.exit(f"構造の絵がありません: {missing}")
        print(f"{len(mols)} 分子ぶんの構造の絵があります")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    keep = set()
    for m in mols:
        p = OUT / f"{m['id']}.svg"
        p.write_text(draw(m["smiles"]), encoding="utf-8")
        keep.add(p.name)
    for p in OUT.glob("*.svg"):
        if p.name not in keep:
            p.unlink()
    print(f"{len(keep)} 個の絵を {OUT.relative_to(ROOT)}/ に書きました")


if __name__ == "__main__":
    main()
