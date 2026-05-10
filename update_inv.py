import sqlite3
from datetime import datetime
from pathlib import Path

import requests
import pandas as pd
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "SteamDB.db"

"""Atualiza os valores de mercado da Steam para os itens do inventario."""

class ManageBd:
    def __init__(self):
        self.apiUpdate()

    def _build_session(self):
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
    
    def apiUpdate(self):
        con = sqlite3.connect(DB_PATH)
        con.execute("PRAGMA foreign_keys = ON")
        cur = con.cursor()

        queryone = """
            SELECT ItensDB.nomeitem, ItensDB.linkacesso, iditemdb, ItensDB.idApi
            FROM InventarioItens
            INNER JOIN ItensDB ON InventarioItens.iditemdb = ItensDB.id
            WHERE InventarioItens.Status is null OR InventarioItens.Status = 'Aguardando';
        """

        try:
            dftoscrap = pd.read_sql(queryone, con)
        except Exception as e:
            input(f"Um erro {e} aconteceu, pressione enter para fechar")
            quit()

        dftoscrap = dftoscrap.drop_duplicates(subset=['iditemdb'])
        total_linhas = len(dftoscrap)
        session = self._build_session()

        for idx, linha in enumerate(dftoscrap.itertuples(), start=1):
            if str(linha.linkacesso) in ("nan", "None", ""):
                queryupdate = "UPDATE InventarioItens SET SteamValues = ? WHERE iditemdb = ?"
                cur.execute(queryupdate, (0.0, int(linha.iditemdb)))
                print(
                    f"O item {linha.nomeitem} ID {linha.iditemdb} na linha {idx} de {total_linhas} nao atualizado, link acesso vazio"
                )
                continue

            if linha.idApi is None:
                print(
                    f"O item {linha.nomeitem} ID {linha.iditemdb} na linha {idx} de {total_linhas} nao atualizado, idApi ausente"
                )
                continue

            headers = {"Referer": str(linha.linkacesso)}
            params = {
                "country": "BR",
                "currency": "7",
                "language": "portuguese",
                "item_nameid": str(int(linha.idApi)),
                "two_factor": "0",
            }
            url = "https://steamcommunity.com/market/itemordershistogram"

            try:
                response = session.get(url, headers=headers, params=params, timeout=30)
            except requests.RequestException as e:
                print(
                    f"O item {linha.nomeitem} ID {linha.iditemdb} na linha {idx} de {total_linhas} nao atualizado, erro de rede: {e}"
                )
                continue

            if response.status_code != 200:
                print(
                    f"O item {linha.nomeitem} ID {linha.iditemdb} na linha {idx} de {total_linhas} nao atualizado, erro retorno API({response.status_code})"
                )
                continue

            data = response.json()
            try:
                steam_order_value = float(data["sell_order_graph"][0][0])
                steam_value = float(data["buy_order_graph"][0][0])
            except (KeyError, IndexError, ValueError) as e:
                print(
                    f"O item {linha.nomeitem} ID {linha.iditemdb} na linha {idx} de {total_linhas} nao atualizado, erro ao extrair valores do JSON: {e}"
                )
                continue

            current_date = datetime.now().strftime("%d/%m/%Y")
            query_update = """
                UPDATE InventarioItens
                SET SteamValues = ?, OrderValue = ?
                WHERE iditemdb = ?
            """
            cur.execute(query_update, (steam_value, steam_order_value, int(linha.iditemdb)))

            query_tracking = """
                INSERT INTO tracking(ID_steam, date_t, order_val, liquid_val)
                VALUES (?, ?, ?, ?)
            """
            cur.execute(query_tracking, (int(linha.iditemdb), current_date, steam_order_value, steam_value))
            print(f"O item {linha.nomeitem} ID {linha.iditemdb} na linha {idx} de {total_linhas} processado com sucesso")

        con.commit()
        con.close()
        input(f"Foram atualizados total de {total_linhas} linhas. Pressione enter para sair.")

if __name__ == "__main__":
    ManageBd()





