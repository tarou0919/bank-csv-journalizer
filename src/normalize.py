"""
normalize.py - Day2 CSV正規化モジュール

各銀行・クレカで異なるCSV構造を、共通の内部フォーマットに変換する。

共通フォーマット (正規化後の列):
  date       : 取引日 (YYYY-MM-DD)
  desc       : 摘要・取引内容
  amount     : 金額 (正の整数。入出金は flow で区別)
  flow       : "out"(出金/支出) または "in"(入金/収入)
  balance    : 残高 (取得できれば。なければ None)

amount_mode による違いを吸収:
  split  : 出金列・入金列が分かれている (銀行) → どちらに値があるかで flow 判定
  single : 金額が1列 (カード) → 原則 out(支出) として扱う
"""

from pathlib import Path

import chardet
import pandas as pd
import yaml

BASE = Path(__file__).resolve().parent.parent
COLMAP_PATH = BASE / "rules" / "column_map.yaml"


def detect_encoding(path: Path) -> str:
    """文字コードを自動判定(銀行CSVはShift-JIS系が多い)。"""
    raw = path.read_bytes()
    guess = chardet.detect(raw)
    enc = guess.get("encoding") or "utf-8"
    # cp932/SHIFT_JIS のゆらぎを吸収
    if enc.lower().replace("-", "").replace("_", "") in ("shiftjis", "sjis"):
        enc = "cp932"
    return enc


def load_column_map() -> dict:
    with open(COLMAP_PATH, encoding="utf-8") as f:
        return yaml.safe_load(f)["formats"]


def _to_int_yen(value) -> int:
    """ '1,234' や '¥1,234' / 空文字 を整数に変換。空・NaNは0。"""
    if value is None:
        return 0
    s = str(value).strip()
    if s == "" or s.lower() == "nan":
        return 0
    for ch in ("¥", "￥", ",", "，", " ", "円"):
        s = s.replace(ch, "")
    if s in ("", "-"):
        return 0
    try:
        return int(float(s))
    except ValueError:
        return 0


def normalize(csv_path: Path, format_key: str, colmap: dict) -> pd.DataFrame:
    """1つのCSVを共通フォーマットのDataFrameに変換する。"""
    if format_key not in colmap:
        raise ValueError(f"未知のフォーマット: {format_key}")

    fmt = colmap[format_key]
    cols = fmt["columns"]
    enc = detect_encoding(csv_path)
    df = pd.read_csv(csv_path, encoding=enc, dtype=str).fillna("")

    records = []
    for _, row in df.iterrows():
        date = str(row.get(cols["date"], "")).strip()
        desc = str(row.get(cols["desc"], "")).strip()
        balance = None
        if "balance" in cols and cols["balance"] in df.columns:
            balance = _to_int_yen(row.get(cols["balance"]))

        if fmt["amount_mode"] == "split":
            withdraw = _to_int_yen(row.get(cols.get("withdraw", "")))
            deposit = _to_int_yen(row.get(cols.get("deposit", "")))
            if withdraw > 0:
                amount, flow = withdraw, "out"
            elif deposit > 0:
                amount, flow = deposit, "in"
            else:
                amount, flow = 0, "out"
        else:  # single
            amount = _to_int_yen(row.get(cols.get("amount", "")))
            flow = "out"  # カード利用は原則 支出

        # 日付や摘要が空の行(ヘッダ残り・合計行など)はスキップ
        if date == "" and desc == "":
            continue

        records.append(
            {
                "date": date,
                "desc": desc,
                "amount": amount,
                "flow": flow,
                "balance": balance,
                "source": fmt["display_name"],
            }
        )

    return pd.DataFrame(records)


if __name__ == "__main__":
    colmap = load_column_map()
    samples = BASE / "samples"

    # サンプルとフォーマットの対応
    targets = [
        ("sample_rakuten_bank.csv", "rakuten_bank"),
        ("sample_rakuten_card.csv", "rakuten_card"),
    ]

    print("=" * 60)
    print(" Day2 CSV正規化テスト")
    print("=" * 60)

    all_frames = []
    for filename, fmt_key in targets:
        path = samples / filename
        if not path.exists():
            print(f"⚠ 見つかりません: {filename}")
            continue
        df = normalize(path, fmt_key, colmap)
        all_frames.append(df)
        print(f"\n📄 {filename}  ({colmap[fmt_key]['display_name']})")
        print(f"   正規化: {len(df)} 行")
        for _, r in df.iterrows():
            sign = "−" if r["flow"] == "out" else "＋"
            print(f"   {r['date']} | {sign}¥{r['amount']:>7,} | {r['desc']}")

    print("\n" + "-" * 60)
    combined = pd.concat(all_frames, ignore_index=True)
    print(f"✅ Day2 完了: 2社 合計 {len(combined)} 行を共通フォーマットに統合")
    print(f"   共通列: {list(combined.columns)}")
