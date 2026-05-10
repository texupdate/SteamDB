import shutil
import sqlite3
from datetime import datetime
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "SteamDB.db"

def backup_db(db_path: Path) -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = db_path.with_name(f"{db_path.stem}.backup_{stamp}.db")
    shutil.copy2(db_path, backup_path)
    return backup_path

def count_rows(cur: sqlite3.Cursor, table_name: str) -> int:
    return int(cur.execute(f"SELECT COUNT(*) FROM {table_name}").fetchone()[0])

def apply_indexes(cur: sqlite3.Cursor) -> None:
    cur.execute("CREATE INDEX IF NOT EXISTS idx_itensdb_nomeitem ON ItensDB(nomeitem)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_itensdb_idApi ON ItensDB(idApi)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_inventario_iditemdb ON InventarioItens(iditemdb)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_inventario_status ON InventarioItens(Status)")
    cur.execute("CREATE INDEX IF NOT EXISTS idx_tracking_idsteam_date ON tracking(ID_steam, date_t)")

def deduplicate_itensdb(cur: sqlite3.Cursor) -> tuple[int, int]:
    groups = cur.execute(
        """
        SELECT nomeitem, MIN(id) AS keep_id
        FROM ItensDB
        GROUP BY nomeitem
        HAVING COUNT(*) > 1
        """
    ).fetchall()

    duplicate_groups = len(groups)
    moved_references = 0

    for nomeitem, keep_id in groups:
        dup_ids = cur.execute(
            "SELECT id FROM ItensDB WHERE nomeitem = ? AND id <> ?",
            (nomeitem, keep_id),
        ).fetchall()

        for (dup_id,) in dup_ids:
            cur.execute("UPDATE InventarioItens SET iditemdb = ? WHERE iditemdb = ?", (keep_id, dup_id))
            moved_references += cur.rowcount

            cur.execute("UPDATE tracking SET ID_steam = ? WHERE ID_steam = ?", (keep_id, dup_id))
            moved_references += cur.rowcount

            cur.execute("DELETE FROM ItensDB WHERE id = ?", (dup_id,))

    return duplicate_groups, moved_references


def create_unique_index(cur: sqlite3.Cursor) -> None:
    cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS uq_itensdb_nomeitem ON ItensDB(nomeitem)")


def main() -> None:
    if not DB_PATH.exists():
        raise FileNotFoundError(f"Banco nao encontrado: {DB_PATH}")

    backup_path = backup_db(DB_PATH)
    print(f"Backup criado: {backup_path.name}")

    con = sqlite3.connect(DB_PATH)
    con.execute("PRAGMA foreign_keys = ON")
    cur = con.cursor()

    before_itens = count_rows(cur, "ItensDB")
    before_inv = count_rows(cur, "InventarioItens")
    before_track = count_rows(cur, "tracking")

    try:
        cur.execute("BEGIN")
        apply_indexes(cur)
        duplicate_groups, moved_references = deduplicate_itensdb(cur)
        create_unique_index(cur)
        con.commit()
    except Exception:
        con.rollback()
        raise
    finally:
        after_itens = count_rows(cur, "ItensDB")
        after_inv = count_rows(cur, "InventarioItens")
        after_track = count_rows(cur, "tracking")
        con.close()

    print("Migracao finalizada com sucesso")
    print(f"ItensDB: {before_itens} -> {after_itens}")
    print(f"InventarioItens: {before_inv} -> {after_inv}")
    print(f"tracking: {before_track} -> {after_track}")
    print(f"Grupos duplicados tratados: {duplicate_groups}")
    print(f"Referencias atualizadas: {moved_references}")


if __name__ == "__main__":
    main()
