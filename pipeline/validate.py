"""Validate every data CSV against data/schema/*.yaml. Exits 1 on any error (CI gate).

Usage: python pipeline/validate.py
"""
from __future__ import annotations

import csv
import datetime as dt
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from common import DATA, load_brands, load_yaml  # noqa: E402

FILES = {"ai_answers": "ai-answers/*/*.csv", "site_checks": "site-checks/*/*.csv", "emails": "emails/*.csv",
         "social_accounts": "social/accounts.csv", "social_posts": "social/posts.csv", "ads": "ads/*.csv"}
WEEK = re.compile(r"^\d{4}-W\d{2}$")


def check_value(col: dict, v: str, brands: set) -> str | None:
    if v == "":
        return "required" if col.get("required") else None
    t = col["type"]
    if t == "enum" and v not in [str(x) for x in col["values"]]:
        return f"{v!r} not in {col['values']}"
    if t == "int":
        try:
            float(v)
        except ValueError:
            return f"{v!r} is not a number"
    if t == "week" and not WEEK.match(v):
        return f"{v!r} is not YYYY-Www"
    if t == "datetime":
        try:
            dt.datetime.fromisoformat(v.replace("Z", "+00:00"))
        except ValueError:
            return f"{v!r} is not ISO datetime"
    if t == "date":
        try:
            dt.date.fromisoformat(v)
        except ValueError:
            return f"{v!r} is not YYYY-MM-DD"
    if t == "brand" and v not in brands:
        return f"unknown brand {v!r}"
    if col.get("pattern") and not re.match(col["pattern"], v):
        return f"{v!r} does not match {col['pattern']}"
    return None


def row_rules(rules: list[str], r: dict) -> list[str]:
    errs = []
    for rule in rules or []:
        cond, req = rule.split(" requires ")
        m = re.match(r"(\w+) (==|in) (.+)", cond)
        field, op, val = m.groups()
        vals = [x.strip() for x in val.strip("()").split(",")] if op == "in" else [val.strip()]
        if r.get(field) in vals:
            m2 = re.match(r"(\w+) in \((.+)\)", req)
            if m2:
                if r.get(m2.group(1)) not in [x.strip() for x in m2.group(2).split(",")]:
                    errs.append(rule)
            elif not r.get(req.strip()):
                errs.append(rule)
    return errs


def main() -> int:
    brands = {b["id"] for b in load_brands()["brands"]}
    errors, checked = [], 0
    for name, pattern in FILES.items():
        schema = load_yaml(DATA / "schema" / f"{name}.yaml")
        cols = schema["columns"]
        for path in sorted(DATA.glob(pattern)):
            if "raw" in path.parts:
                continue
            with open(path, encoding="utf-8", newline="") as f:
                reader = csv.DictReader(f)
                expected = [c["name"] for c in cols]
                if reader.fieldnames != expected:
                    errors.append(f"{path}: header {reader.fieldnames} != schema {expected}")
                    continue
                seen = set()
                for i, r in enumerate(reader, start=2):
                    checked += 1
                    for c in cols:
                        e = check_value(c, r[c["name"]], brands)
                        if e:
                            errors.append(f"{path}:{i} {c['name']}: {e}")
                    for e in row_rules(schema.get("row_rules"), r):
                        errors.append(f"{path}:{i} rule failed: {e}")
                    key = tuple(r[k] for k in schema.get("unique", []))
                    if key in seen:
                        errors.append(f"{path}:{i} duplicate key {key}")
                    seen.add(key)
    for e in errors[:200]:
        print("ERROR", e)
    print(f"{checked} rows checked, {len(errors)} errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
