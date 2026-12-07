# src/app.py

import os
import sqlite3
import time
from pathlib import Path
from typing import Any, Optional

import sqlglot
from sqlglot import exp
from openai import OpenAI
from pydantic import BaseModel

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "data" / "receipts.db"
DB_URI = f"file:{DB_PATH.as_posix()}?mode=ro"
PROMPT_PATH = BASE_DIR / "prompts" / "text_to_sql.txt"

from dotenv import load_dotenv

load_dotenv(BASE_DIR / ".env.local")

SCHEMA_COLUMNS = {
    "categories": {"id", "name"},
    "merchants": {"id", "name", "city", "default_category_id"},
    "receipts": {"id", "merchant_id", "purchase_date", "total_amount", "is_refund", "original_receipt_id"},
    "line_items": {"id", "receipt_id", "category_id", "item_name", "quantity", "unit_price", "line_total"},
}
ALL_COLUMNS = set().union(*SCHEMA_COLUMNS.values())

# Egységárak ($ / 1M token)
MODEL_PRICING = {
    "gpt-4o-mini-2024-07-18": (0.15, 0.60),
    "gpt-4o-mini": (0.15, 0.60),
    "qwen/qwen3.8-27b": (0.035, 1.50)

}


class SQLResponse(BaseModel):
    answerable: bool
    sql: Optional[str] = None
    reasoning: str


def get_client(provider: str) -> OpenAI:
    if provider == "openai":
        return OpenAI(api_key=os.environ["OPENAI_API_KEY"])
    if provider == "groq":
        return OpenAI(
            base_url="https://api.groq.com/openai/v1",
            api_key=os.environ["GROQ_API_KEY"],
        )
    elif provider == "openrouter":
        return OpenAI(
        api_key=os.environ["OPENROUTER_API_KEY"],
        base_url="https://openrouter.ai/api/v1",
    )
    raise ValueError(f"Ismeretlen provider: {provider}")


def validate_sql(sql: str) -> None:
    if not sql or not sql.strip():
        raise ValueError("Üres SQL lekérdezés.")

    statements = sqlglot.parse(sql, read="sqlite")
    if len(statements) != 1 or not isinstance(statements[0], exp.Select):
        raise ValueError("Csak pontosan egyetlen SELECT utasítás engedélyezett.")

    tree = statements[0]
    cte_names = {cte.alias_or_name.lower() for cte in tree.find_all(exp.CTE)}
    aliases = {a.alias.lower() for a in tree.find_all(exp.Alias) if a.alias}

    # 1. Táblák ellenőrzése
    for tbl in tree.find_all(exp.Table):
        tname = tbl.name.lower()
        if tname and tname not in SCHEMA_COLUMNS and tname not in cte_names:
            raise ValueError(f"Nem létező tábla: {tbl.name}")

    # 2. Oszlopok ellenőrzése
    for col in tree.find_all(exp.Column):
        cname = col.name.lower()
        if cname != "*" and cname not in ALL_COLUMNS and cname not in aliases:
            raise ValueError(f"Nem létező oszlop: {col.name}")


def run_readonly_sql(sql: str, timeout_sec: float = 1.0) -> list[tuple[Any, ...]]:
    conn = sqlite3.connect(DB_URI, uri=True)
    start = time.monotonic()

    def check_timeout() -> int:
        return 1 if (time.monotonic() - start) > timeout_sec else 0

    conn.set_progress_handler(check_timeout, 1000)
    try:
        return conn.execute(sql).fetchall()
    finally:
        conn.close()


def calc_cost(model: str, in_tok: int, out_tok: int) -> float:
    in_price, out_price = MODEL_PRICING.get(model, (0.0, 0.0))
    return (in_tok * in_price + out_tok * out_price) / 1_000_000


def call_and_validate(
    client: OpenAI, model: str, messages: list[dict[str, str]]
) -> dict[str, Any]:
    resp = client.chat.completions.create(
        model=model,
        temperature=0.0,
        top_p=1.0,
        max_tokens=512,
        response_format={"type": "json_object"},
        messages=messages,
    )
    raw = resp.choices[0].message.content or ""
    in_tok = resp.usage.prompt_tokens if resp.usage else 0
    out_tok = resp.usage.completion_tokens if resp.usage else 0

    try:
        parsed = SQLResponse.model_validate_json(raw)
        if not parsed.answerable:
            if parsed.sql is not None:
                raise ValueError("Ha answerable=false, az sql mezőnek null-nak kell lennie.")
            return {
                "ok": True, "parsed": parsed.model_dump(), "result": None,
                "error": None, "raw": raw, "in_tok": in_tok, "out_tok": out_tok,
            }

        validate_sql(parsed.sql or "")
        rows = run_readonly_sql(parsed.sql)
        return {
            "ok": True, "parsed": parsed.model_dump(), "result": rows,
            "error": None, "raw": raw, "in_tok": in_tok, "out_tok": out_tok,
        }
    except Exception as e:
        return {
            "ok": False, "parsed": None, "result": None,
            "error": f"{type(e).__name__}: {e}", "raw": raw,
            "in_tok": in_tok, "out_tok": out_tok,
        }


def ask(question: str, provider: str, model: str) -> dict[str, Any]:
    system_prompt = PROMPT_PATH.read_text(encoding="utf-8")
    client = get_client(provider)

    # 1. kör (nyers próbálkozás)
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": question},
    ]
    first = call_and_validate(client, model, messages)

    total_in = first["in_tok"]
    total_out = first["out_tok"]
    fallback_used = False
    fallback_ok = False
    final = first

    # 2. kör (1-körös hiba-visszacsatolásos fallback, csak ha az 1. elbukott)
    if not first["ok"]:
        fallback_used = True
        retry_messages = messages + [
            {"role": "assistant", "content": first["raw"]},
            {
                "role": "user",
                "content": (
                    f"Your previous response failed validation with this error:\n{first['error']}\n"
                    "Fix the JSON/SQL query, or set answerable=false and sql=null if the database cannot answer."
                ),
            },
        ]
        second = call_and_validate(client, model, retry_messages)
        total_in += second["in_tok"]
        total_out += second["out_tok"]
        fallback_ok = second["ok"]
        final = second

    return {
        "question": question,
        "provider": provider,
        "model": model,
        "first_pass_ok": first["ok"],
        "first_pass_error": first["error"],
        "fallback_used": fallback_used,
        "fallback_ok": fallback_ok,
        "status": "ok" if final["ok"] else "fallback_failed",
        "parsed": final["parsed"],
        "result": final["result"],
        "final_error": final["error"],
        "final_raw": final["raw"],
        "input_tokens": total_in,
        "output_tokens": total_out,
        "cost_usd": round(calc_cost(model, total_in, total_out), 6),
    }


if __name__ == "__main__":
    q = "How much did I spend on Dining?"
    for prov, mod in [
        ("groq", "qwen/qwen3.8-27b"),
        ("openai", "gpt-4o-mini-2024-07-18"),
    ]:
        print(f"\n--- Teszt: {prov} / {mod} ---")
        res = ask(q, provider=prov, model=mod)
        print("Státusz:", res["status"], "| Fallback:", res["fallback_used"])
        print("SQL:", res["parsed"]["sql"] if res["parsed"] else None)
        print("Eredmény:", res["result"])
        print("Tokenek:", res["input_tokens"], "in /", res["output_tokens"], "out | Költség: $", res["cost_usd"])
        if not res["first_pass_ok"]:
            print("1. kör hiba:", res["first_pass_error"])
        if res["final_error"]:
            print("Végső hiba:", res["final_error"])
        print("Nyers válasz:", res["final_raw"])