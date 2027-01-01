#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0"]
# ///
"""parts/*.yaml を型番・機能・ID で検索する CLI (検索層 = 構造化 YAML + CLI)。

使い方:
  ./scripts/query.py                         # 全件一覧
  ./scripts/query.py --type module           # type で絞り込み
  ./scripts/query.py --mpn MAX98357          # mpn 部分一致
  ./scripts/query.py --function i2s_bclk     # デフォルトで i2s_bclk のピンを持つ部品 (今すぐ結線可)
  ./scripts/query.py --capable i2s_bclk      # pinmux 含め i2s_bclk になりうる部品 (発見用)
  ./scripts/query.py --id max98357a --pins   # 指定部品のピン一覧表示
"""
from __future__ import annotations

import argparse
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
PARTS_DIR = ROOT / "parts"


def load_parts() -> list[dict]:
    if not PARTS_DIR.is_dir():
        return []
    return [yaml.safe_load(f.read_text(encoding="utf-8")) for f in sorted(PARTS_DIR.glob("*.yaml"))]


def main() -> int:
    ap = argparse.ArgumentParser(description="circuit-registry の部品検索")
    ap.add_argument("--id")
    ap.add_argument("--type", choices=["ic", "board", "module"])
    ap.add_argument("--mpn", help="mpn 部分一致 (大小無視)")
    ap.add_argument("--function", help="この function (デフォルト機能) を持つピンがある部品。今すぐ結線可なものだけ")
    ap.add_argument("--capable", help="function or alt_functions で X になりうる部品 (pinmux 含む、配線設計の発見用)")
    ap.add_argument("--pins", action="store_true", help="ヒットした部品のピン一覧も表示")
    args = ap.parse_args()

    parts = load_parts()
    if not parts:
        print("parts/*.yaml がありません。")
        return 0

    def match(p: dict) -> bool:
        if args.id and p.get("id") != args.id:
            return False
        if args.type and p.get("type") != args.type:
            return False
        if args.mpn and args.mpn.lower() not in (p.get("mpn") or "").lower():
            return False
        if args.function and not any(
            pin.get("function") == args.function for pin in (p.get("pins") or [])
        ):
            return False
        if args.capable and not any(
            pin.get("function") == args.capable
            or args.capable in (pin.get("alt_functions") or [])
            for pin in (p.get("pins") or [])
        ):
            return False
        return True

    hits = [p for p in parts if match(p)]
    if not hits:
        print("該当なし")
        return 0

    for p in hits:
        v = p.get("verified_at") or "draft"
        print(f"- {p.get('id')} [{p.get('type')}] {p.get('mpn') or ''}  ({v})")
        print(f"    {p.get('description', '')}")
        if args.pins:
            for pin in p.get("pins") or []:
                conn = pin.get("connector", "")
                num = pin.get("number", "")
                pos = f"{conn}-{num}" if conn else str(num)
                fn = pin.get("function", "")
                alt = pin.get("alt_functions") or []
                fn_disp = f"{fn} (+{','.join(alt)})" if alt else fn
                lvl = (pin.get("electrical") or {}).get("level", "")
                print(f"      {pos:>6}  {pin['name']:<10} {fn_disp:<28} {lvl}")
    print(f"\n{len(hits)} 件ヒット")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
