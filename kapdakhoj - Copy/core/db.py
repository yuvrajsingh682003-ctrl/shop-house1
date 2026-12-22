import os
import sqlite3
from datetime import datetime

from flask import g
from werkzeug.security import generate_password_hash

import config

_SCHEMA_INITIALIZERS = []


def register_schema_init(fn):
    """Any new module can register its own CREATE TABLE / migration function here."""
    if fn not in _SCHEMA_INITIALIZERS:
        _SCHEMA_INITIALIZERS.append(fn)


def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(config.DB_PATH, timeout=15)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
        g.db.execute("PRAGMA busy_timeout = 10000")
    return g.db


def close_db(error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def add_column_if_missing(conn, table_name, column_name, column_def):
    """Safely adds new columns to existing live databases without wiping shop data."""
    existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table_name})").fetchall()}
    if column_name not in existing:
        conn.execute(f"ALTER TABLE {table_name} ADD COLUMN {column_name} {column_def}")


def _init_core_schema(conn):
    conn.execute("""
        CREATE TABLE IF NOT EXISTS shops (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_name TEXT NOT NULL,
            owner_name TEXT NOT NULL,
            username TEXT UNIQUE NOT NULL,
            password_hash TEXT NOT NULL,
            city_area TEXT DEFAULT '',
            phone TEXT DEFAULT '',
            created_at TEXT NOT NULL
        )
    """)

    # Non-destructive upgrades for shops
    add_column_if_missing(conn, "shops", "address", "TEXT DEFAULT ''")
    add_column_if_missing(conn, "shops", "latitude", "REAL")
    add_column_if_missing(conn, "shops", "longitude", "REAL")
    add_column_if_missing(conn, "shops", "place_id", "TEXT DEFAULT ''")
    add_column_if_missing(conn, "shops", "map_source", "TEXT DEFAULT ''")

    conn.execute("""
        CREATE TABLE IF NOT EXISTS items (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id INTEGER NOT NULL,
            name TEXT NOT NULL,
            category TEXT NOT NULL,
            size TEXT DEFAULT '',
            color TEXT DEFAULT '',
            price REAL NOT NULL DEFAULT 0,
            quantity INTEGER NOT NULL DEFAULT 0,
            in_stock INTEGER NOT NULL DEFAULT 1,
            image_filename TEXT DEFAULT '',
            updated_at TEXT NOT NULL,
            FOREIGN KEY (shop_id) REFERENCES shops (id) ON DELETE CASCADE
        )
    """)

    # Non-destructive upgrades for rich catalog, trending & MRP pricing
    add_column_if_missing(conn, "items", "mrp", "REAL")
    add_column_if_missing(conn, "items", "description", "TEXT DEFAULT ''")
    add_column_if_missing(conn, "items", "is_trending", "INTEGER NOT NULL DEFAULT 0")
    add_column_if_missing(conn, "items", "views_count", "INTEGER NOT NULL DEFAULT 0")
    add_column_if_missing(conn, "items", "badge_label", "TEXT DEFAULT ''")
    add_column_if_missing(conn, "items", "created_at", "TEXT DEFAULT ''")
    conn.execute("UPDATE items SET created_at = updated_at WHERE created_at IS NULL OR created_at = ''")

    # Multi-photo gallery per item (1,000+ photos per shop supported)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS item_images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            filename TEXT NOT NULL,
            sort_order INTEGER NOT NULL DEFAULT 0,
            created_at TEXT NOT NULL,
            FOREIGN KEY (item_id) REFERENCES items (id) ON DELETE CASCADE
        )
    """)

    # Customer reviews & 1-5 star ratings (item_id IS NULL = shop review)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS reviews (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id INTEGER NOT NULL,
            item_id INTEGER,
            reviewer_name TEXT NOT NULL,
            rating INTEGER NOT NULL CHECK (rating BETWEEN 1 AND 5),
            comment TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (shop_id) REFERENCES shops (id) ON DELETE CASCADE,
            FOREIGN KEY (item_id) REFERENCES items (id) ON DELETE CASCADE
        )
    """)

    # Owner "New Updates" / announcements feed inside each shop storefront
    conn.execute("""
        CREATE TABLE IF NOT EXISTS shop_updates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            shop_id INTEGER NOT NULL,
            title TEXT NOT NULL,
            message TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (shop_id) REFERENCES shops (id) ON DELETE CASCADE
        )
    """)

    # Performance indexes for 500-1,000+ items per shop
    conn.execute("CREATE INDEX IF NOT EXISTS idx_items_shop_id ON items (shop_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_items_updated ON items (updated_at)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_items_trending ON items (shop_id, is_trending)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_item_images_item ON item_images (item_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_reviews_shop ON reviews (shop_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_reviews_item ON reviews (item_id)")
    conn.execute("CREATE INDEX IF NOT EXISTS idx_shop_updates_shop ON shop_updates (shop_id)")

    if config.SEED_DEMO_SHOP:
        count = conn.execute("SELECT COUNT(*) FROM shops").fetchone()[0]
        if count == 0:
            now = datetime.now().strftime("%Y-%m-%d %H:%M")
            cur = conn.execute(
                """INSERT INTO shops (shop_name, owner_name, username, password_hash, city_area, phone, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (
                    "Sharma Garments (Demo)",
                    "Rajesh Sharma",
                    "demo_shop",
                    generate_password_hash("1234"),
                    "Main Market",
                    "9876543210",
                    now,
                ),
            )
            demo_id = cur.lastrowid
            sample_items = [
                (demo_id, "Cotton Formal Shirt", "Shirt", "M, L, XL", "White", 899, 1299, 12, 1, "", "Breathable pure cotton office wear shirt.", 1, 18, "Bestseller", now, now),
                (demo_id, "Slim Fit Denim Jeans", "Jeans", "30, 32, 34", "Dark Blue", 1499, 1999, 6, 1, "", "Stretchable comfort denim jeans.", 1, 11, "Hot", now, now),
                (demo_id, "Festive Silk Kurta", "Kurta / Ethnic", "L, XL", "Maroon", 1899, 2499, 4, 1, "", "Rich festive silk blend kurta.", 0, 5, "New", now, now),
            ]
            conn.executemany(
                """INSERT INTO items
                   (shop_id, name, category, size, color, price, mrp, quantity, in_stock, image_filename,
                    description, is_trending, views_count, badge_label, created_at, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                sample_items,
            )
            conn.execute(
                """INSERT INTO shop_updates (shop_id, title, message, created_at)
                   VALUES (?, ?, ?, ?)""",
                (demo_id, "Fresh Stock Arrived!", "New cotton shirts and stretch denim jeans now available in all sizes.", now),
            )


def init_all_dbs():
    os.makedirs(config.UPLOAD_FOLDER, exist_ok=True)
    conn = sqlite3.connect(config.DB_PATH, timeout=15)
    conn.execute("PRAGMA journal_mode = WAL")
    conn.execute("PRAGMA foreign_keys = ON")
    _init_core_schema(conn)
    for fn in _SCHEMA_INITIALIZERS:
        fn(conn)
    conn.commit()
    conn.close()

