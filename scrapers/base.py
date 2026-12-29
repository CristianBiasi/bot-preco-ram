"""Cliente HTTP (curl_cffi) compartilhado + classe base dos scrapers."""
import logging
import time
from typing import List, Optional

from curl_cffi import requests

import config
from models import Produto

log = logging.getLogger("scraper")

HEADERS = {
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8",
}
_MARCADORES_BLOQUEIO = ("just a moment", "cf-chl", "access denied", "robot check",
                        "digite os caracteres", "attention required", "px-captcha")


class BloqueioError(Exception):
    pass


def parse_preco(txt: str) -> Optional[float]:
    """'R$ 1.299,90' | 'R$ 1,023.52' | 'R$ 179.99' | 'R$ 1.299' -> float."""
    import re
    m = re.search(r"(\d[\d.,]*)", txt or "")
    if not m:
        return None
    s = m.group(1).rstrip(".,")
    dec = re.search(r"[.,](\d{1,2})$", s)          # separador decimal = último, se seguido de 1-2 dígitos
    if dec:
        inteiro = re.sub(r"[.,]", "", s[: dec.start()])
        s = f"{inteiro}.{dec.group(1)}"
    else:
        s = re.sub(r"[.,]", "", s)
    try:
        return float(s)
    except ValueError:
        return None

class Scraper:
    loja = ""
    url = ""

    def __init__(self):
        self.session = requests.Session(impersonate=config.IMPERSONATE)

    def fetch(self, url: Optional[str] = None) -> str:
        url = url or self.url
        ultimo = None
        for tentativa in range(1, config.RETRIES + 1):
            try:
                r = self.session.get(url, headers=HEADERS, timeout=config.TIMEOUT)
                log.info("[%s] GET %s -> %s (%d bytes)", self.loja, url, r.status_code, len(r.text))
                if r.status_code in (403, 429, 503):
                    raise BloqueioError(f"HTTP {r.status_code}")
                if r.status_code != 200:
                    raise RuntimeError(f"HTTP {r.status_code}")
                baixo = r.text[:200_000].lower()
                if len(r.text) < 60_000 and any(m in baixo for m in _MARCADORES_BLOQUEIO):
                    raise BloqueioError("página de desafio/captcha")
                return r.text
            except Exception as e:  # rede, timeout, bloqueio
                ultimo = e
                log.warning("[%s] tentativa %d/%d falhou: %s", self.loja, tentativa, config.RETRIES, e)
                time.sleep(2 * tentativa)
        raise ultimo  # type: ignore[misc]

    def parse(self, html: str) -> List[Produto]:
        raise NotImplementedError

    def scrape(self) -> List[Produto]:
        """Nunca levanta: erro de loja => lista vazia + log."""
        try:
            produtos = self._coletar()
            log.info("[%s] %d produtos extraídos", self.loja, len(produtos))
            if not produtos:
                log.warning("[%s] 0 produtos — layout mudou ou bloqueio silencioso?", self.loja)
            return produtos
        except Exception as e:
            log.error("[%s] FALHOU: %s: %s", self.loja, type(e).__name__, e)
            return []

    def _coletar(self) -> List[Produto]:
        return self.parse(self.fetch())