import os


def _float(nome: str, padrao: float) -> float:
    try:
        return float(os.getenv(nome, padrao))
    except ValueError:
        return padrao


# --- Regras de alerta ---
PRECO_ALVO = _float("PRECO_ALVO", 700.0)       # R$ - alerta se preço <= alvo
QUEDA_MINIMA_REAIS = _float("QUEDA_MINIMA_REAIS", 15.0)
QUEDA_MINIMA_PERCENT = _float("QUEDA_MINIMA_PERCENT", 3.0)

# --- HTTP ---
TIMEOUT = int(_float("HTTP_TIMEOUT", 30))
RETRIES = int(_float("HTTP_RETRIES", 3))
IMPERSONATE = os.getenv("IMPERSONATE", "chrome")
MAX_PAGINAS = int(_float("MAX_PAGINAS", 60))    # teto de segurança; percorre TODAS as páginas até acabar

# --- Armazenamento ---
HISTORICO_PATH = os.getenv("HISTORICO_PATH", "historico.json")

# --- Telegram (nunca hardcode; use env/secrets) ---
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "").strip()
CHAT_ID = os.getenv("CHAT_ID", "").strip().strip('"').strip("'").strip()

# --- Resumo Top N a cada rodada ---
ENVIAR_TOP_N = os.getenv("ENVIAR_TOP_N", "1") == "1"
TOP_N = int(_float("TOP_N", 5))

# --- Escopo da busca ---
APENAS_DESKTOP = os.getenv("APENAS_DESKTOP", "1") == "1"   # exclui SO-DIMM/notebook
APENAS_1X16 = os.getenv("APENAS_1X16", "1") == "1"         # só pente único 1x16GB (exclui kit 2x8)
APENAS_NACIONAL = os.getenv("APENAS_NACIONAL", "1") == "1" # exclui importados (Amazon Global / envio do exterior)
PRAZO_MAX_ENTREGA_DIAS = int(_float("PRAZO_MAX_ENTREGA_DIAS", 20))  # entrega > N dias => tratado como importado
