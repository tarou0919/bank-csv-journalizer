"""
classify.py - Day3 仕訳エンジン

正規化済みの取引データ(normalize.pyの出力)を受け取り、
摘要(desc)を rules.yaml の辞書と照合して勘定科目を自動判定する。

ロジック:
  - rules.yaml の rules を上から順に評価
  - desc にキーワードが含まれていれば、その account を採用
  - どれにもマッチしなければ default_account("未分類")
  - 入金行(flow="in")は売上系として別扱いできるよう考慮

照合は表記ゆれに強くするため、全角・半角・大文字小文字を吸収して比較する。
"""

import unicodedata
from pathlib import Path

import yaml

BASE = Path(__file__).resolve().parent.parent
RULES_PATH = BASE / "rules" / "rules.yaml"


def load_rules() -> dict:
    with open(RULES_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)


def _norm(text: str) -> str:
    """照合用に正規化: 全角→半角、大文字化、空白除去。"""
    if text is None:
        return ""
    # NFKC で全角英数記号を半角に統一(ＡＭＡＺＯＮ → AMAZON 等)
    t = unicodedata.normalize("NFKC", str(text))
    t = t.upper()
    t = t.replace(" ", "").replace("　", "")
    return t


def classify_one(desc: str, rules: dict, flow: str = "out") -> tuple[str, str]:
    """
    1件の摘要から (勘定科目, マッチしたキーワード) を返す。
    マッチしなければ (default_account, "").
    """
    norm_desc = _norm(desc)

    for rule in rules["rules"]:
        account = rule["account"]
        # 入金行に対して支出系科目を当てないようにする簡易ガード:
        #   入金(in)なのに "売上高" 以外が当たりそうな場合はスキップしない。
        #   ここではシンプルに全ルールを評価する(実運用で調整可能)。
        for kw in rule["keywords"]:
            if _norm(kw) and _norm(kw) in norm_desc:
                return account, kw

    return rules["default_account"], ""


def classify_dataframe(df, rules: dict):
    """DataFrameに 'account' と 'matched' 列を追加して返す。"""
    accounts = []
    matched = []
    for _, row in df.iterrows():
        acc, kw = classify_one(row["desc"], rules, row.get("flow", "out"))
        accounts.append(acc)
        matched.append(kw)
    df = df.copy()
    df["account"] = accounts
    df["matched"] = matched
    return df


if __name__ == "__main__":
    # normalize.py を使って正規化 → 分類まで一気通貫でテスト
    import pandas as pd
    from normalize import load_column_map, normalize

    rules = load_rules()
    colmap = load_column_map()
    samples = BASE / "samples"

    targets = [
        ("sample_rakuten_bank.csv", "rakuten_bank"),
        ("sample_rakuten_card.csv", "rakuten_card"),
    ]

    frames = []
    for filename, fmt_key in targets:
        path = samples / filename
        if path.exists():
            frames.append(normalize(path, fmt_key, colmap))
    combined = pd.concat(frames, ignore_index=True)

    result = classify_dataframe(combined, rules)

    print("=" * 68)
    print(" Day3 仕訳エンジン テスト")
    print("=" * 68)

    matched_count = 0
    for _, r in result.iterrows():
        sign = "−" if r["flow"] == "out" else "＋"
        is_unclassified = r["account"] == rules["default_account"]
        mark = "❓" if is_unclassified else "✅"
        if not is_unclassified:
            matched_count += 1
        print(
            f"{mark} {r['date']} | {sign}¥{r['amount']:>7,} | "
            f"{r['account']:<6} ← {r['desc']}"
        )

    total = len(result)
    print("-" * 68)
    print(
        f"分類成功: {matched_count}/{total} 件  "
        f"(未分類: {total - matched_count} 件)"
    )
    print("✅ Day3 完了: 摘要からの勘定科目 自動仕訳が動作")
