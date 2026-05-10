import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "SteamDB.db"

def create_market_tables(cur: sqlite3.Cursor) -> None:
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS MarketWatch (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            source TEXT NOT NULL DEFAULT 'steam_market',
            is_active INTEGER NOT NULL DEFAULT 1,
            prioridade INTEGER NOT NULL DEFAULT 100,
            created_at TEXT NOT NULL DEFAULT (datetime('now')),
            updated_at TEXT NOT NULL DEFAULT (datetime('now')),
            UNIQUE(item_id, source)
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS MarketSnapshot (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            collected_at TEXT NOT NULL,
            buy_price REAL,
            sell_price REAL,
            spread_abs REAL,
            spread_pct REAL,
            buy_volume REAL,
            sell_volume REAL,
            status_coleta TEXT NOT NULL DEFAULT 'ok',
            erro TEXT
        )
        """
    )

    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS OpportunityScore (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            item_id INTEGER NOT NULL,
            score REAL NOT NULL,
            component_liquidez REAL,
            component_spread REAL,
            component_momentum REAL,
            component_volatilidade REAL,
            generated_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
        """
    )

def create_market_indexes(cur: sqlite3.Cursor) -> None:
    cur.execute("CREATE INDEX IF NOT EXISTS idx_marketwatch_item_active ON MarketWatch(item_id, is_active)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_marketsnapshot_item_collected ON MarketSnapshot(item_id, collected_at)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_marketsnapshot_status ON MarketSnapshot(status_coleta)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_opportunityscore_item_generated ON OpportunityScore(item_id, generated_at)")

def seed_market_watch_from_inventory(cur: sqlite3.Cursor) -> int:
    cur.execute(
        """
        INSERT OR IGNORE INTO MarketWatch (item_id, source, is_active, prioridade)
        SELECT DISTINCT iditemdb, 'steam_market', 1, 100
        FROM InventarioItens
        WHERE iditemdb IS NOT NULL
        """
    )
    return cur.rowcount

def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Banco nao encontrado: {DB_PATH}")

    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    cur = con.cursor()

    try:
        cur.execute("BEGIN")
        create_market_tables(cur)
        create_market_indexes(cur)
        inserted_watch = seed_market_watch_from_inventory(cur)
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        con.close()

    print("Migracao fase 3 aplicada com sucesso")
    print(f"Itens inseridos em MarketWatch a partir do inventario: {inserted_watch}")


if __name__ == "__main__":
    main()
