"""
Entrypoint para iniciar o servidor web local do SteamDB.
Uso:
    python run_webapp.py
    python run_webapp.py --port 8080
    python run_webapp.py --host 0.0.0.0 --port 8000
"""
import argparse
import sys
from pathlib import Path
import uvicorn
# Garante que o diretório raiz do projeto está no sys.path
ROOT = Path(__file__).resolve().parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="SteamDB Web Dashboard")
    parser.add_argument("--host", default="127.0.0.1", help="Host (padrão: 127.0.0.1)")
    parser.add_argument("--port", type=int, default=8000, help="Porta (padrão: 8000)")
    parser.add_argument("--reload", action="store_true", help="Modo auto-reload (dev)")
    args = parser.parse_args()

    print(f"\n  SteamDB Dashboard → http://{args.host}:{args.port}\n")
    uvicorn.run(
        "webapp.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level="info",
    )
