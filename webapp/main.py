from fastapi import FastAPI, Request, Form, Query, BackgroundTasks
from fastapi.responses import HTMLResponse, RedirectResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pathlib import Path
from typing import Optional
import subprocess
import sys
import threading
from datetime import datetime
from .db import get_con

BASE_DIR = Path(__file__).resolve().parent

app = FastAPI(title="SteamDB Dashboard")
app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")
templates = Jinja2Templates(directory=str(BASE_DIR / "templates"))


def _fmt_brl(value) -> str:
    """Formata valor para BRL com vírgula e 2 casas decimais."""
    if value is None or value == "":
        return "—"
    try:
        return f"R$ {float(value):.2f}".replace(".", ",")
    except (ValueError, TypeError):
        return str(value)


templates.env.filters["brl"] = _fmt_brl


# ─── Estado global de coleta ─────────────────────────────────────────────────

coleta_status = {
    "rodando": False,
    "ultima_execucao": None,
    "resultado": None,
    "erro": None,
}


def _executar_coleta_background():
    """Executa collect_market_watch.py em subprocess."""
    global coleta_status
    coleta_status["rodando"] = True
    coleta_status["erro"] = None
    try:
        script_path = Path(__file__).resolve().parent.parent / "collect_market_watch.py"
        result = subprocess.run(
            [sys.executable, str(script_path)],
            capture_output=True,
            text=True,
            timeout=300,  # 5min max
        )
        coleta_status["resultado"] = {
            "returncode": result.returncode,
            "stdout": result.stdout[-2000:] if len(result.stdout) > 2000 else result.stdout,
            "stderr": result.stderr[-1000:] if len(result.stderr) > 1000 else result.stderr,
        }
        if result.returncode != 0:
            coleta_status["erro"] = f"Erro (exit {result.returncode}): {result.stderr[:500]}"
    except subprocess.TimeoutExpired:
        coleta_status["erro"] = "Timeout: coleta demorou mais de 5 minutos"
    except Exception as e:
        coleta_status["erro"] = f"Exceção: {str(e)}"
    finally:
        coleta_status["rodando"] = False
        coleta_status["ultima_execucao"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")


@app.on_event("startup")
async def startup_event():
    """Roda coleta de mercado em background ao iniciar o servidor."""
    threading.Thread(target=_executar_coleta_background, daemon=True).start()


# ─── Pagina inicial ──────────────────────────────────────────────────────────

@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    with get_con() as con:
        stats = dict(con.execute("""
            SELECT
                (SELECT COUNT(*) FROM ItensDB)            AS total_itens,
                (SELECT COUNT(*) FROM MarketWatch WHERE is_active=1) AS watch_ativos,
                (SELECT COUNT(*) FROM MarketSnapshot)     AS total_snapshots,
                (SELECT COUNT(*) FROM InventarioItens)    AS inventario
        """).fetchone())
    return templates.TemplateResponse(request, "index.html", {"stats": stats})


# ─── Watchlist ────────────────────────────────────────────────────────────────

@app.get("/watchlist", response_class=HTMLResponse)
def watchlist(request: Request, page: int = 1, search: str = ""):
    per_page = 50
    offset = (page - 1) * per_page
    like = f"%{search}%"
    with get_con() as con:
        total = con.execute(
            "SELECT COUNT(*) FROM MarketWatch mw JOIN ItensDB i ON i.id = mw.item_id WHERE i.nomeitem LIKE ?",
            (like,)
        ).fetchone()[0]
        rows = con.execute(
            """
            SELECT mw.id, mw.item_id, i.nomeitem, i.categoria, mw.is_active, mw.prioridade,
                   ms.buy_price, ms.sell_price, ms.spread_pct, ms.collected_at
            FROM MarketWatch mw
            JOIN ItensDB i ON i.id = mw.item_id
            LEFT JOIN MarketSnapshot ms ON ms.id = (
                SELECT id FROM MarketSnapshot WHERE item_id = mw.item_id
                ORDER BY collected_at DESC LIMIT 1
            )
            WHERE i.nomeitem LIKE ?
            ORDER BY mw.prioridade ASC, i.nomeitem ASC
            LIMIT ? OFFSET ?
            """,
            (like, per_page, offset)
        ).fetchall()
    total_pages = max(1, (total + per_page - 1) // per_page)
    return templates.TemplateResponse(request, "watchlist.html", {
        "rows": rows, "search": search, "page": page,
        "total_pages": total_pages, "total": total
    })


@app.post("/watchlist/toggle")
def toggle_watch(item_id: int = Form(...), is_active: int = Form(...)):
    new_state = 0 if is_active else 1
    with get_con() as con:
        con.execute("UPDATE MarketWatch SET is_active=? WHERE item_id=?", (new_state, item_id))
    return RedirectResponse("/watchlist", status_code=303)


@app.post("/watchlist/priority")
def update_priority(item_id: int = Form(...), prioridade: int = Form(...)):
    with get_con() as con:
        con.execute("UPDATE MarketWatch SET prioridade=? WHERE item_id=?", (prioridade, item_id))
    return RedirectResponse("/watchlist", status_code=303)


# ─── Busca de itens no DB para adicionar na watchlist ────────────────────────

@app.get("/items/search", response_class=HTMLResponse)
def items_search(request: Request, q: str = "", page: int = 1):
    per_page = 50
    offset = (page - 1) * per_page
    rows, total = [], 0
    if q:
        like = f"%{q}%"
        with get_con() as con:
            total = con.execute(
                "SELECT COUNT(*) FROM ItensDB WHERE nomeitem LIKE ?", (like,)
            ).fetchone()[0]
            rows = con.execute(
                """
                SELECT i.id, i.nomeitem, i.categoria, i.idApi,
                       mw.is_active, mw.prioridade
                FROM ItensDB i
                LEFT JOIN MarketWatch mw ON mw.item_id = i.id
                WHERE i.nomeitem LIKE ?
                ORDER BY i.nomeitem ASC
                LIMIT ? OFFSET ?
                """,
                (like, per_page, offset)
            ).fetchall()
    total_pages = max(1, (total + per_page - 1) // per_page)
    return templates.TemplateResponse(request, "items_search.html", {
        "rows": rows, "q": q,
        "page": page, "total_pages": total_pages, "total": total
    })


@app.post("/items/add-watch")
def add_to_watch(item_id: int = Form(...), prioridade: int = Form(100), q: str = Form("")):
    with get_con() as con:
        con.execute(
            "INSERT OR IGNORE INTO MarketWatch (item_id, source, is_active, prioridade) VALUES (?, 'steam_market', 1, ?)",
            (item_id, prioridade)
        )
    return RedirectResponse(f"/items/search?q={q}", status_code=303)


@app.post("/items/remove-watch")
def remove_from_watch(item_id: int = Form(...), q: str = Form("")):
    with get_con() as con:
        con.execute("DELETE FROM MarketWatch WHERE item_id=?", (item_id,))
    return RedirectResponse(f"/items/search?q={q}", status_code=303)


# ─── Snapshots / historico de item ───────────────────────────────────────────

@app.get("/items/{item_id}/history", response_class=HTMLResponse)
def item_history(request: Request, item_id: int, limit: int = 100):
    with get_con() as con:
        item = con.execute("SELECT * FROM ItensDB WHERE id=?", (item_id,)).fetchone()
        if not item:
            return HTMLResponse("Item nao encontrado", status_code=404)
        snapshots = con.execute(
            """
            SELECT collected_at, buy_price, sell_price, spread_abs, spread_pct,
                   buy_volume, sell_volume, status_coleta, erro
            FROM MarketSnapshot
            WHERE item_id = ?
            ORDER BY collected_at DESC
            LIMIT ?
            """,
            (item_id, limit)
        ).fetchall()
    return templates.TemplateResponse(request, "item_history.html", {
        "item": item, "snapshots": snapshots
    })


# ─── Coleta manual ───────────────────────────────────────────────────────────

@app.get("/collect", response_class=HTMLResponse)
def collect_page(request: Request):
    return templates.TemplateResponse(request, "collect.html", {
        "status": coleta_status
    })


@app.post("/collect/run")
def collect_run():
    """Dispara coleta em background."""
    if coleta_status["rodando"]:
        return JSONResponse({"erro": "Coleta já está em execução"}, status_code=409)
    threading.Thread(target=_executar_coleta_background, daemon=True).start()
    return JSONResponse({"sucesso": True, "mensagem": "Coleta iniciada em background"})


@app.get("/collect/status")
def collect_status_api():
    """Retorna status da coleta (para polling via JS)."""
    return JSONResponse(coleta_status)


# ─── Inventario ──────────────────────────────────────────────────────────────

@app.get("/inventario", response_class=HTMLResponse)
def inventario(request: Request, search: str = "", page: int = 1):
    per_page = 50
    offset = (page - 1) * per_page
    like = f"%{search}%"
    with get_con() as con:
        total = con.execute(
            """SELECT COUNT(*) FROM InventarioItens inv
               JOIN ItensDB i ON i.id = inv.iditemdb WHERE i.nomeitem LIKE ?""",
            (like,)
        ).fetchone()[0]
        rows = con.execute(
            """
            SELECT inv.id, i.nomeitem, i.categoria, inv.quantidade, inv.valor,
                   inv.datacompra, inv.SteamValues, inv.OrderValue,
                   inv.Target, inv.Status, inv.ValorVenda
            FROM InventarioItens inv
            JOIN ItensDB i ON i.id = inv.iditemdb
            WHERE i.nomeitem LIKE ?
            ORDER BY i.nomeitem ASC
            LIMIT ? OFFSET ?
            """,
            (like, per_page, offset)
        ).fetchall()
    total_pages = max(1, (total + per_page - 1) // per_page)
    return templates.TemplateResponse(request, "inventario.html", {
        "rows": rows, "search": search, "page": page,
        "total_pages": total_pages, "total": total
    })
