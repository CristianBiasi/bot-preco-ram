"""Cliente HTTP (curl_cffi) compartilhado + classe base dos scrapers."""
import logging
import time
from typing import List, Optional

from curl_cffi import requests
from curl_cffi.const import CurlHttpVersion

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

def aplicar_desconto_cupom(preco: float, codigo: str, texto: str = ""):
    """Extrai código e desconto (% ou R$) de um selo/descrição de cupom.
    Retorna (novo_preco, codigo_limpo, preco_sem_cupom_ou_None)."""
    import re
    codigo = re.sub(r"^\s*cupom\s*:?\s*", "", (codigo or "").strip(), flags=re.I).strip()
    txt = (texto or "").strip()
    if not codigo:
        m_cod = re.search(r"cupom\s*:?\s*([A-Z0-9_-]{3,25})", txt, flags=re.I)
        if m_cod and m_cod.group(1).lower() not in ("off", "pix", "desconto", "inserido", "limitados"):
            codigo = m_cod.group(1).upper()

    m_pct = re.search(r"(\d+(?:[.,]\d+)?)\s*%\s*(?:off|de\s+desconto|com\s+cupom|no\s+cupom)?", txt, flags=re.I)
    if m_pct and ("%" in txt):
        pct = float(m_pct.group(1).replace(",", "."))
        if 0 < pct < 90:
            novo = round(preco * (1 - pct / 100), 2)
            return novo, (codigo or f"{pct:g}%"), round(preco, 2)

    m_val = re.search(r"(?:ganhe|economize|desconto\s+de)\s*r\$\s*(\d+(?:[.,]\d+)?)", txt, flags=re.I)
    if m_val:
        val = parse_preco(m_val.group(1))
        if val and 0 < val < preco:
            novo = round(preco - val, 2)
            return novo, (codigo or f"R$ {val:.2f}"), round(preco, 2)

    return preco, codigo, None


class Scraper:
    loja = ""
    url = ""

    def __init__(self):
        self.falhou = False   # True se a loja deu erro/bloqueio/0 produtos nesta rodada
        self.motivo = ""      # motivo curto da falha (aviso no Telegram)
        self.paginas_falhas = 0   # páginas extras que falharam (cobertura parcial)
        self.session = requests.Session(impersonate=config.IMPERSONATE)

    def _requisitar(self, session: requests.Session, url: str, usar_http1: bool = False) -> str:
        headers = dict(HEADERS)
        kwargs = {"headers": headers, "timeout": config.TIMEOUT}
        if usar_http1:
            headers["Connection"] = "close"
            kwargs["http_version"] = CurlHttpVersion.V1_1
        r = session.get(url, **kwargs)
        log.info("[%s] GET%s %s -> %s (%d bytes)",
                 self.loja, " (fallback HTTP/1.1)" if usar_http1 else "", url, r.status_code, len(r.text))
        baixo = r.text[:200_000].lower()
        eh_desafio = any(m in baixo for m in _MARCADORES_BLOQUEIO)
        if r.status_code == 403 or (r.status_code in (429, 503) and eh_desafio):
            raise BloqueioError(f"Bloqueio WAF/IP (HTTP {r.status_code})")
        if len(r.text) < 60_000 and eh_desafio:
            raise BloqueioError("Página de desafio anti-bot/CAPTCHA")
        if r.status_code != 200:
            raise RuntimeError(f"HTTP {r.status_code}")
        return r.text

    def fetch(self, url: Optional[str] = None) -> str:
        url = url or self.url
        # Método 1: sessão primária (HTTP/2). Fast-fail imediato em bloqueio WAF/CAPTCHA.
        try:
            return self._requisitar(self.session, url, usar_http1=False)
        except BloqueioError:
            raise
        except Exception as e:
            ultimo = e
            log.warning("[%s] método primário falhou (%s)%s",
                        self.loja, e, "; tentando fallback HTTP/1.1" if config.FALLBACK_HTTP1 else "")

        # Método 2: fallback legítimo para erros transitórios (nova sessão limpa em HTTP/1.1).
        tentativas_extras = max(0, config.RETRIES - 1)
        for idx in range(1, tentativas_extras + 1):
            time.sleep(2 * idx)
            try:
                if config.FALLBACK_HTTP1:
                    with requests.Session(impersonate=config.IMPERSONATE) as sess_fb:
                        return self._requisitar(sess_fb, url, usar_http1=True)
                return self._requisitar(self.session, url, usar_http1=False)
            except BloqueioError:
                raise
            except Exception as e:
                ultimo = e
                log.warning("[%s] tentativa extra %d/%d falhou: %s", self.loja, idx, tentativas_extras, e)
        raise ultimo  # type: ignore[misc]

    def parse(self, html: str) -> List[Produto]:
        raise NotImplementedError

    def scrape(self) -> List[Produto]:
        """Nunca levanta: erro de loja => lista vazia + log."""
        try:
            produtos = self._coletar()
            log.info("[%s] %d produtos extraídos", self.loja, len(produtos))
            if not produtos:
                self.falhou = True
                self.motivo = "0 produtos (layout mudou ou bloqueio)"
                log.warning("[%s] 0 produtos — layout mudou ou bloqueio silencioso?", self.loja)
            return produtos
        except BloqueioError as e:
            self.falhou = True
            self.motivo = str(e)[:80]
            log.error("[%s] BLOQUEADO: %s", self.loja, e)
            return []
        except Exception as e:
            self.falhou = True
            self.motivo = f"{type(e).__name__}: {e}"[:80]
            log.error("[%s] FALHOU: %s: %s", self.loja, type(e).__name__, e)
            return []

    def _coletar(self) -> List[Produto]:
        return self.parse(self.fetch())

    def enriquecer(self, produtos: List[Produto]) -> None:
        """Hook opcional pós-filtro (ex.: buscar % de cupom só para candidatos válidos)."""
        return None

    def paginar(self, url_da_pagina, primeira_html: str = None, ultima: int = None) -> List[Produto]:
        """Percorre TODAS as páginas (1..ultima, ou até vir vazia/repetida), com teto MAX_PAGINAS.
        Falha numa página => retry (fetch) e, se persistir, log de erro e segue com o que tem."""
        out, vistos = [], set()
        limite = min(ultima or config.MAX_PAGINAS, config.MAX_PAGINAS)
        pg = 1
        while pg <= limite:
            try:
                html = primeira_html if (pg == 1 and primeira_html) else self.fetch(url_da_pagina(pg))
                novos = [p for p in self.parse(html) if p.url not in vistos]
            except Exception as e:
                self.paginas_falhas += 1
                log.error("[%s] página %d falhou (%s) — ofertas dessa página podem ter sido perdidas", self.loja, pg, e)
                if pg == 1:
                    raise
                pg += 1
                continue
            if not novos:
                break
            vistos.update(p.url for p in novos)
            out += novos
            pg += 1
        log.info("[%s] %d páginas percorridas", self.loja, pg - 1)
        return out