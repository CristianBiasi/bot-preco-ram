import os


def _float(nome: str, padrao: float) -> float:
    try:
        return float(os.getenv(nome, padrao))
    except ValueError:
        return padrao


# --- Regras de alerta ---
PRECO_ALVO = _float("PRECO_ALVO", 700.0)       # R$ - alerta se preÃ§o <= alvo
QUEDA_MINIMA_REAIS = _float("QUEDA_MINIMA_REAIS", 15.0)
QUEDA_MINIMA_PERCENT = _float("QUEDA_MINIMA_PERCENT", 3.0)

# --- HTTP ---
TIMEOUT = int(_float("HTTP_TIMEOUT", 30))
RETRIES = int(_float("HTTP_RETRIES", 3))
IMPERSONATE = os.getenv("IMPERSONATE", "chrome")
MAX_PAGINAS = int(_float("MAX_PAGINAS", 3))     # pÃ¡ginas por loja (KaBuM!/Pichau)

# --- Armazenamento ---
HISTORICO_PATH = os.getenv("HISTORICO_PATH", "historico.json")

# --- Telegram (nunca hardcode; use env/secrets) ---
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN", "")
CHAT_ID = os.getenv("CHAT_ID", "")
