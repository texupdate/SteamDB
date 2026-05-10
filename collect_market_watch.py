import argparse
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "SteamDB.db"
STEAM_HISTOGRAM_URL = "https://steamcommunity.com/market/itemordershistogram"

@dataclass
class WatchItem:
    item_id: int
    nomeitem: str
    linkacesso: str
    id_api: int

class MarketWatchCollector:
    def __init__(
        self,
        db_path: Path,
        batch_size: int = 100,
        timeout: int = 30,
        limit: Optional[int] = None,
        dry_run: bool = False,
    ) -> None:
        self.db_path = db_path
        self.batch_size = batch_size
        self.timeout = timeout
        self.limit = limit
        self.dry_run = dry_run
        self.session = self._build_session()

    def _build_session(self) -> requests.Session:
        session = requests.Session()
        retry = Retry(
            total=3,
            backoff_factor=1,
            status_forcelist=[429, 500, 502, 503, 504],
            allowed_methods=["GET"],
        )
        adapter = HTTPAdapter(max_retries=retry)
        session.mount("https://", adapter)
        session.mount("http://", adapter)
        return session

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path)
        con.execute("PRAGMA foreign_keys = ON")
        return con

    def _load_watch_items(self, cur: sqlite3.Cursor) -> list[WatchItem]:
        query = """
            SELECT mw.item_id, i.nomeitem, i.linkacesso, i.idApi
            FROM MarketWatch mw
            INNER JOIN ItensDB i ON i.id = mw.item_id
            WHERE mw.is_active = 1
              AND i.idApi IS NOT NULL
              AND i.linkacesso IS NOT NULL
              AND TRIM(i.linkacesso) <> ''
              AND i.linkacesso <> 'Blank'
            ORDER BY mw.prioridade ASC, mw.id ASC
        """
        params: tuple = ()
        if self.limit is not None and self.limit > 0:
            query += " LIMIT ?"
            params = (self.limit,)

        rows = cur.execute(query, params).fetchall()
        return [WatchItem(int(r[0]), str(r[1]), str(r[2]), int(r[3])) for r in rows]

    def _extract_price_volume(self, payload: dict, graph_key: str) -> tuple[Optional[float], Optional[float]]:
        graph = payload.get(graph_key) or []
        if not graph:
            return None, None

        first = graph[0]
        if len(first) < 2:
            return None, None

        try:
            price = float(first[0])
        except (TypeError, ValueError):
            price = None

        volume_raw = str(first[1]).replace(",", "")
        try:
            volume = float(volume_raw)
        except ValueError:
            volume = None

        return price, volume

    def _build_snapshot_row(self, item: WatchItem, payload: dict) -> tuple:
        buy_price, buy_volume = self._extract_price_volume(payload, "buy_order_graph")
        sell_price, sell_volume = self._extract_price_volume(payload, "sell_order_graph")

        spread_abs = None
        spread_pct = None
        if buy_price is not None and sell_price is not None:
            spread_abs = sell_price - buy_price
            if sell_price > 0:
                spread_pct = (spread_abs / sell_price) * 100.0

        collected_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return (
            item.item_id,
            collected_at,
            buy_price,
            sell_price,
            spread_abs,
            spread_pct,
            buy_volume,
            sell_volume,
            "ok",
            None,
        )

    def _build_error_row(self, item: WatchItem, error_message: str) -> tuple:
        collected_at = datetime.now(timezone.utc).isoformat(timespec="seconds")
        return (
            item.item_id,
            collected_at,
            None,
            None,
            None,
            None,
            None,
            None,
            "erro",
            error_message[:500],
        )

    def run(self) -> None:
        if not self.db_path.exists():
            raise FileNotFoundError(f"Banco nao encontrado: {self.db_path}")

        con = self._connect()
        cur = con.cursor()

        try:
            items = self._load_watch_items(cur)
            if not items:
                print("Nenhum item elegivel encontrado em MarketWatch")
                return

            print(f"Itens elegiveis para coleta: {len(items)}")
            insert_sql = """
                INSERT INTO MarketSnapshot (
                    item_id,
                    collected_at,
                    buy_price,
                    sell_price,
                    spread_abs,
                    spread_pct,
                    buy_volume,
                    sell_volume,
                    status_coleta,
                    erro
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """

            success = 0
            failed = 0
            pending_writes = 0

            for idx, item in enumerate(items, start=1):
                headers = {"Referer": item.linkacesso}
                params = {
                    "country": "BR",
                    "currency": "7",
                    "language": "portuguese",
                    "item_nameid": str(item.id_api),
                    "two_factor": "0",
                }

                try:
                    response = self.session.get(
                        STEAM_HISTOGRAM_URL,
                        headers=headers,
                        params=params,
                        timeout=self.timeout,
                    )
                    response.raise_for_status()
                    payload = response.json()
                    row = self._build_snapshot_row(item, payload)
                    success += 1
                except Exception as exc:
                    row = self._build_error_row(item, str(exc))
                    failed += 1

                if not self.dry_run:
                    cur.execute(insert_sql, row)
                    pending_writes += 1
                    if pending_writes >= self.batch_size:
                        con.commit()
                        pending_writes = 0

                print(f"[{idx}/{len(items)}] {item.nomeitem} -> {row[8]}")

            if not self.dry_run and pending_writes > 0:
                con.commit()

            print(f"Coleta finalizada | sucesso={success} | erro={failed} | dry_run={self.dry_run}")
        finally:
            con.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Coleta snapshots para itens da MarketWatch")
    parser.add_argument("--db-path", default=str(DB_PATH), help="Caminho do banco SQLite")
    parser.add_argument("--batch-size", type=int, default=100, help="Quantidade de inserts antes de commit")
    parser.add_argument("--timeout", type=int, default=30, help="Timeout por chamada HTTP (segundos)")
    parser.add_argument("--limit", type=int, default=None, help="Limita quantidade de itens processados")
    parser.add_argument("--dry-run", action="store_true", help="Executa coleta sem gravar no banco")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    collector = MarketWatchCollector(
        db_path=Path(args.db_path),
        batch_size=args.batch_size,
        timeout=args.timeout,
        limit=args.limit,
        dry_run=args.dry_run,
    )
    collector.run()


if __name__ == "__main__":
    main()
