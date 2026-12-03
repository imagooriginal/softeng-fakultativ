# src/verify_refs.py
import json
import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
questions = json.loads((BASE_DIR / "data" / "questions.json").read_text(encoding="utf-8"))
refs = {r["id"]: r for r in json.loads((BASE_DIR / "data" / "reference_sql.json").read_text(encoding="utf-8"))}

conn = sqlite3.connect(f"file:{(BASE_DIR / 'data' / 'receipts.db').as_posix()}?mode=ro", uri=True)

for q in questions:
    r = refs[q["id"]]
    print(f"\n{q['id']} {q['question']}")
    if not r["answerable"]:
        print("  REF SQL: None (megválaszolhatatlan)")
        continue
    rows = conn.execute(r["sql"]).fetchall()
    print(f"  REF SQL: {r['sql']}")
    print(f"  KIMENET ({len(rows)} sor): {rows[:5]}{' ...' if len(rows) > 5 else ''}")

conn.close()