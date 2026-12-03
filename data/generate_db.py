# data/generate_db.py
import os
import random
import sqlite3
from datetime import date, timedelta

DB_PATH = os.path.join("data", "receipts.db")
random.seed(42)

CATEGORIES = [
    "Groceries", "Dining", "Electronics", "Transport",
    "Pharmacy", "Clothing", "Utilities", "Entertainment",
]

MERCHANTS = [
    ("FreshMart", "Austin", "Groceries"),
    ("GreenBasket", "Austin", "Groceries"),
    ("DailyMarket", "Denver", "Groceries"),
    ("BeanHouse", "Austin", "Dining"),
    ("PastaCorner", "Chicago", "Dining"),
    ("BurgerLab", "Denver", "Dining"),
    ("TechCorner", "Austin", "Electronics"),
    ("VoltStore", "Seattle", "Electronics"),
    ("MetroRide", "Chicago", "Transport"),
    ("CityFuel", "Austin", "Transport"),
    ("QuickCab", "Seattle", "Transport"),
    ("HealthPlus", "Austin", "Pharmacy"),
    ("CareDrop", "Denver", "Pharmacy"),
    ("UrbanWear", "Chicago", "Clothing"),
    ("NordicThreads", "Seattle", "Clothing"),
    ("StyleHub", "Austin", "Clothing"),
    ("PowerGrid Co", "Austin", "Utilities"),
    ("ClearNet ISP", "Austin", "Utilities"),
    ("StarCinema", "Denver", "Entertainment"),
    ("SoundStage", "Chicago", "Entertainment"),
]

ITEMS_BY_CAT = {
    "Groceries": [("Milk", 3.5), ("Bread", 4.2), ("Apples", 5.0), ("Pasta", 2.8), ("Coffee Beans", 12.5), ("Cheese", 6.4)],
    "Dining": [("Latte", 5.2), ("Pasta Bowl", 16.5), ("Burger Combo", 14.0), ("Salad", 11.5), ("Espresso", 3.5)],
    "Electronics": [("USB-C Cable", 15.0), ("Wireless Mouse", 34.9), ("Headphones", 79.0), ("Power Bank", 45.0)],
    "Transport": [("Bus Pass", 12.0), ("Fuel", 48.0), ("Airport Ride", 32.5), ("Parking Fee", 8.0)],
    "Pharmacy": [("Painkillers", 9.5), ("Vitamin D", 14.0), ("Bandages", 6.0), ("Cough Syrup", 11.2)],
    "Clothing": [("T-Shirt", 22.0), ("Jeans", 58.0), ("Socks Pack", 12.5), ("Jacket", 95.0)],
    "Utilities": [("Electricity Bill", 85.0), ("Internet Plan", 55.0), ("Water Bill", 38.0)],
    "Entertainment": [("Movie Ticket", 15.5), ("Concert Pass", 65.0), ("Popcorn", 8.5), ("Board Game", 34.0)],
}


def build_db():
    os.makedirs("data", exist_ok=True)
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)

    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute("PRAGMA foreign_keys = ON;")

    cur.executescript("""
        CREATE TABLE categories (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL UNIQUE
        );
        CREATE TABLE merchants (
            id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            city TEXT NOT NULL,
            default_category_id INTEGER NOT NULL REFERENCES categories(id)
        );
        CREATE TABLE receipts (
            id INTEGER PRIMARY KEY,
            merchant_id INTEGER NOT NULL REFERENCES merchants(id),
            purchase_date TEXT NOT NULL,
            total_amount REAL NOT NULL,
            is_refund INTEGER NOT NULL CHECK (is_refund IN (0, 1)),
            original_receipt_id INTEGER REFERENCES receipts(id)
        );
        CREATE TABLE line_items (
            id INTEGER PRIMARY KEY,
            receipt_id INTEGER NOT NULL REFERENCES receipts(id),
            category_id INTEGER NOT NULL REFERENCES categories(id),
            item_name TEXT NOT NULL,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            line_total REAL NOT NULL
        );
    """)

    # 1. Categories (8 sor)
    cat_id_map = {}
    for name in CATEGORIES:
        cur.execute("INSERT INTO categories (name) VALUES (?)", (name,))
        cat_id_map[name] = cur.lastrowid

    # 2. Merchants (20 sor)
    merchant_info = []
    for name, city, def_cat in MERCHANTS:
        cid = cat_id_map[def_cat]
        cur.execute(
            "INSERT INTO merchants (name, city, default_category_id) VALUES (?, ?, ?)",
            (name, city, cid),
        )
        merchant_info.append((cur.lastrowid, def_cat))

    # 3. Receipts (105 normál + 15 visszatérítés = 120 sor) és Line items (pontosan 360 sor)
    # Tételek darabszáma nyugtánként úgy, hogy az összeg pontosan 360 legyen:
    # 105 normál nyugta: összesen 335 tétel; 15 refund: összesen 25 tétel.
    normal_item_counts = [3] * 105
    for _ in range(20):  # +20 tétel elosztva (2..5 tétel/nyugta variációhoz)
        normal_item_counts[random.randrange(105)] += 1
    for _ in range(15):
        i, j = random.sample(range(105), 2)
        if normal_item_counts[i] > 1:
            normal_item_counts[i] -= 1
            normal_item_counts[j] += 1

    start_date = date(2025, 1, 1)
    normal_receipts = []  # (receipt_id, merchant_id, purchase_date, items_list)

    for idx in range(105):
        m_id, def_cat = random.choice(merchant_info)
        p_date = start_date + timedelta(days=random.randint(0, 345))
        n_items = normal_item_counts[idx]

        items = []
        for _ in range(n_items):
            # 20% eséllyel eltérő kategória (tudatos buktató a default_category_id-hoz)
            if random.random() < 0.20:
                cat_name = random.choice([c for c in CATEGORIES if c != def_cat])
            else:
                cat_name = def_cat
            item_name, base_price = random.choice(ITEMS_BY_CAT[cat_name])
            unit_price = round(base_price * random.uniform(0.85, 1.15), 2)
            qty = random.randint(1, 3)
            line_total = round(qty * unit_price, 2)
            items.append((cat_id_map[cat_name], item_name, qty, unit_price, line_total))

        total_amount = round(sum(x[4] for x in items), 2)
        cur.execute(
            "INSERT INTO receipts (merchant_id, purchase_date, total_amount, is_refund, original_receipt_id) "
            "VALUES (?, ?, ?, 0, NULL)",
            (m_id, p_date.isoformat(), total_amount),
        )
        r_id = cur.lastrowid
        for cid, iname, qty, uprice, ltotal in items:
            cur.execute(
                "INSERT INTO line_items (receipt_id, category_id, item_name, quantity, unit_price, line_total) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (r_id, cid, iname, qty, uprice, ltotal),
            )
        normal_receipts.append((r_id, m_id, p_date, items))

    # 15 visszatérítés (összesen 25 tétellel: 10 db 2-tételes + 5 db 1-tételes)
    refund_counts = [2] * 10 + [1] * 5
    candidates = [r for r in normal_receipts if len(r[3]) >= 2]
    chosen_originals = random.sample(candidates, 15)

    for (orig_id, m_id, orig_date, orig_items), k in zip(chosen_originals, refund_counts):
        refund_date = min(date(2025, 12, 31), orig_date + timedelta(days=random.randint(1, 14)))
        ref_items = random.sample(orig_items, k)
        total_refund = round(-sum(x[4] for x in ref_items), 2)

        cur.execute(
            "INSERT INTO receipts (merchant_id, purchase_date, total_amount, is_refund, original_receipt_id) "
            "VALUES (?, ?, ?, 1, ?)",
            (m_id, refund_date.isoformat(), total_refund, orig_id),
        )
        r_id = cur.lastrowid
        for cid, iname, qty, uprice, ltotal in ref_items:
            cur.execute(
                "INSERT INTO line_items (receipt_id, category_id, item_name, quantity, unit_price, line_total) "
                "VALUES (?, ?, ?, ?, ?, ?)",
                (r_id, cid, iname, qty, uprice, round(-ltotal, 2)),
            )

    conn.commit()

    # Gyors ellenőrzés
    for tbl in ["categories", "merchants", "receipts", "line_items"]:
        cnt = cur.execute(f"SELECT COUNT(*) FROM {tbl}").fetchone()[0]
        print(f"{tbl:12s}: {cnt} sor")
    conn.close()


if __name__ == "__main__":
    build_db()