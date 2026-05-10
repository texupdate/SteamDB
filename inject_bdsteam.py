import os
import re
import sqlite3
import time
from pathlib import Path

import requests
import pandas as pd
from playwright.sync_api import sync_playwright
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "SteamDB.db"
ENV_PATH = BASE_DIR / "steam.env"

load_dotenv(ENV_PATH)

class UpdateBdsteam:

    def __init__(self):
        self.usersteam = os.getenv("USERSTEAM")
        self.passsteam = os.getenv("PASSSTEAM")
        self.scraper_api_key = os.getenv("SCRAPERAPI_KEY")

        if not self.scraper_api_key:
            raise RuntimeError("SCRAPERAPI_KEY deve estar definido em steam.env")

        self.browser = sync_playwright().start().chromium.launch(headless=False)
        context = self.browser.new_context()
        self.page = context.new_page()
        try:
            bdlinks = self._coletar_links_com_fallback()
            tipcat = input("Defina um tipo de categoria para esse input")
            self.validarbd(bdlinks, str(tipcat))
            self.extrair_item_nameid_requests()
        finally:
            self.browser.close()

    def _coletar_links_com_fallback(self):
        try:
            print("Iniciando mapeamento em modo anonimo...")
            return self.get_links()
        except Exception as anon_err:
            if not self.usersteam or not self.passsteam:
                raise RuntimeError(
                    "Falha no modo anonimo. Defina USERSTEAM e PASSSTEAM em steam.env para usar fallback autenticado."
                ) from anon_err

            print("Falha no modo anonimo. Tentando mapeamento autenticado...")
            self.acessar_steam()
            return self.get_links()

    def inputbd(self, cur, nameitem, linkitem, categitem):
        strsqlipt = """INSERT INTO ItensDB(nomeitem, linkacesso, categoria)
                        VALUES(?, ?, ?)"""
        valueslis = (str(nameitem), str(linkitem), str(categitem))
        cur.execute(strsqlipt, valueslis)

    def acessar_steam(self):
        self.page.goto("https://steamcommunity.com/market/")
        self.page.click("#global_action_menu >> text=iniciar sessão")
        div = self.page.locator("div[text=\"Iniciar sessão com o nome de usuário\"]")
        time.sleep(2)
        div.page.fill("input[type=\"text\"]",self.usersteam)
        self.page.fill("input[type=\"password\"]", self.passsteam)
        # Click button:has-text("Iniciar sessão")
        self.page.click("button:has-text(\"Iniciar sessão\")")
        # Input Verify Code
        print("Favor verifique o código de verificação da steam.")
        while True:
            try: 
                self.page.wait_for_load_state()
                self.page.inner_text('button[id="account_pulldown"]', timeout=2000)
                break
            except:
                time.sleep(2)
                continue
    
    def get_links(self):

        self.page.goto("https://steamcommunity.com/market/search?appid=730")
        search_input = 'input[title="Buscar nomes de itens no Mercado..."]'
        self.page.fill(search_input, input("Insira o termo de pesquisa: "))
        self.page.press(search_input, 'Enter')
        self.page.wait_for_timeout(3000)
        #Locate the pages final number
        lastpagelink = self.page.locator('span[class="market_paging_pagelink"]').last.inner_text()
        self.page.click('div[data-sorttype="name"]')
        listlinks=[]
        listnames=[]
        lastpage = int(lastpagelink)+1
        for npage in range(lastpage):
            for nrng in range(10):
                reslink = 'a[id="resultlink_'+str(nrng)+'"]'
                resname = 'span[id="result_'+str(nrng)+'_name"]'
                try:
                    listlinks.append(str(self.page.locator(str(reslink)).get_attribute("href",timeout=4000)))
                except:
                    listlinks.append("Blank")
                try:
                    listnames.append(str(self.page.locator(str(resname)).inner_text(timeout=4000)))
                except:
                    listnames.append("Blank")
            self.page.click('span[id="searchResults_btn_next"]')
            self.page.wait_for_timeout(5000)
        finalframe = pd.DataFrame(columns=['Links', 'Name'])
        finalframe['Links'] = listlinks
        finalframe['Name'] = listnames
        finalframe.to_excel("TesteFrame.xlsx", index=False)
        return finalframe
      
    def validarbd(self, dfsql, tipcateg):
        def buscarbd(cur, strbusc):
            strsql = "SELECT count(*) FROM ItensDB WHERE nomeitem = ?"
            cur.execute(strsql, (strbusc,))
            data = cur.fetchone()[0]
            return data

        con = sqlite3.connect(DB_PATH)
        cur = con.cursor()
        ctipt = 0
        for nlink in dfsql.itertuples():
            retdata = buscarbd(cur, str(nlink.Name))
            if retdata == 0:
                self.inputbd(cur, str(nlink.Name), str(nlink.Links), str(tipcateg))
                ctipt = ctipt + 1
        con.commit()
        con.close()
        print("Foram realizados %s inputs no banco de dados" % ctipt)
        
    def extrair_item_nameid_requests(self):
        con = sqlite3.connect(DB_PATH)
        cur = con.cursor()
        queryone = '''SELECT linkacesso, id, idApi FROM ItensDB WHERE idApi is null; '''
        queryone = re.sub('[\n\r]', '', queryone)
        dftoscrap = pd.read_sql(queryone, con)
        dftoscrap = dftoscrap.drop_duplicates(subset=['id'])
        total_linhas = len(dftoscrap)

        for idx, linha in enumerate(dftoscrap.itertuples(), start=1):
            target_url = str(linha.linkacesso)
            scraper_url = f"http://api.scraperapi.com?api_key={self.scraper_api_key}&url={target_url}"
            try:
                response = requests.get(scraper_url, timeout=30)
                if response.status_code != 200:
                    print({f"error in {linha.id}": f"Status {response.status_code}"})

                match = re.search(r"Market_LoadOrderSpread\(\s*(\d+)\s*\);", response.text)
                if match:
                    print(f"Processando linha {idx} de {total_linhas}", {"item_name_id": match.group(1)})
                    idApi = int(match.group(1))
                    queryupdate = "UPDATE ItensDB SET idApi = ? WHERE id = ?"
                    cur.execute(queryupdate, (idApi, int(linha.id)))
                else:
                    print({f"error in {linha.id}": "item_name_id not found"})
            except Exception as e:
                print({f"error in {linha.id}": str(e)})

        con.commit()
        con.close()

if __name__ == "__main__":
    UpdateBdsteam()