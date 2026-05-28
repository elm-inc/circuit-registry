#!/usr/bin/env -S uv run --script
# /// script
# requires-python = ">=3.11"
# dependencies = ["pyyaml>=6.0", "jsonschema>=4.21"]
# ///
"""parts/*.yaml を schema/part.schema.json + lint 規則で検証する。

ADR-0001: 登録データは人手検証済み curated SSOT。出典なき登録を禁止し、
ピン番号/名の重複や検証前ドラフトを機械検出する。

使い方:
  ./scripts/validate.py              # parts/ 全件
  ./scripts/validate.py parts/x.yaml # 指定ファイルのみ
終了コード: エラーがあれば 1。warning のみなら 0。
"""
from __future__ import annotations

import datetime
import sys
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator, FormatChecker


def normalize(obj):
    """YAML が date/datetime に解釈した値を ISO 文字列へ (例: verified_at)。"""
    if isinstance(obj, dict):
        return {k: normalize(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [normalize(v) for v in obj]
    if isinstance(obj, (datetime.date, datetime.datetime)):
        return obj.isoformat()
    return obj

ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = ROOT / "schema" / "part.schema.json"
PARTS_DIR = ROOT / "parts"


def load_schema() -> dict:
    import json

    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


def build_validator() -> Draft202012Validator:
    """format (date/uri) を実際に強制する validator。

    jsonschema は format_checker 未指定だと format を素通しするため、
    依存追加なしで効く date/uri チェッカを登録する。
    """
    fmt = FormatChecker()

    @fmt.checks("date", raises=ValueError)
    def _date(value):  # noqa: ANN001
        if isinstance(value, str):
            datetime.date.fromisoformat(value)
        return True

    @fmt.checks("uri", raises=ValueError)
    def _uri(value):  # noqa: ANN001
        if isinstance(value, str) and "://" not in value:
            raise ValueError("URI にスキームがありません")
        return True

    return Draft202012Validator(load_schema(), format_checker=fmt)


def lint(part: dict) -> tuple[list[str], list[str]]:
    """スキーマでは表せない規則。(errors, warnings) を返す。"""
    errors: list[str] = []
    warnings: list[str] = []
    pins = part.get("pins") or []

    # (connector, number) の一意性 (複数ヘッダ基板に対応)
    keys = [(p.get("connector"), p["number"]) for p in pins if "number" in p]
    dup_key = {k for k in keys if keys.count(k) > 1}
    if dup_key:
        errors.append(f"ピン番号の重複 (connector, number): {sorted(map(str, dup_key))}")

    # 電源/GND 系は同名が複数あって正常 (GND が複数等) なので除外して名前重複を検出
    power_fns = {"power", "gnd", "regulator_out"}
    sig_names = [p["name"] for p in pins if p.get("function") not in power_fns]
    dup_name = {n for n in sig_names if sig_names.count(n) > 1}
    if dup_name:
        errors.append(f"信号ピン名の重複: {sorted(dup_name)}")

    if not part.get("verified_at"):
        warnings.append("verified_at 未設定 (ドラフト = 人手検証前)")

    return errors, warnings


def main(argv: list[str]) -> int:
    validator = build_validator()

    if argv:
        files = [Path(a) for a in argv]
    else:
        files = sorted(PARTS_DIR.glob("*.yaml")) if PARTS_DIR.is_dir() else []

    if not files:
        print("検証対象の parts/*.yaml がありません (空)。")
        return 0

    total_errors = 0
    total_warnings = 0
    seen_ids: dict[str, str] = {}
    for f in files:
        data = normalize(yaml.safe_load(f.read_text(encoding="utf-8")))
        errors = [
            f"  [schema] {'/'.join(map(str, e.path)) or '(root)'}: {e.message}"
            for e in validator.iter_errors(data)
        ]
        lint_errors, warnings = lint(data) if isinstance(data, dict) else ([], [])

        # id の一意性 / ファイル名一致 (parts/<id>.yaml 不変条件)
        pid = data.get("id") if isinstance(data, dict) else None
        if pid:
            if pid != f.stem:
                lint_errors.append(f"id '{pid}' がファイル名 '{f.stem}' と不一致")
            if pid in seen_ids:
                lint_errors.append(f"id '{pid}' が重複 ({seen_ids[pid]})")
            else:
                seen_ids[pid] = f.name

        errors += [f"  [lint] {m}" for m in lint_errors]

        status = "NG" if errors else ("warn" if warnings else "OK")
        print(f"{status}: {f.name}")
        for e in errors:
            print(e)
        for w in warnings:
            print(f"  [warn] {w}")
        total_errors += len(errors)
        total_warnings += len(warnings)

    print(f"\n=== {len(files)} ファイル / エラー {total_errors} / warning {total_warnings} ===")
    return 1 if total_errors else 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
