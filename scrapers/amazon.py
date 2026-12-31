from functools import lru_cache
from typing import List

from bs4 import BeautifulSoup

from models import Produto
from scrapers.base import Scraper, aplicar_desconto_cupom, parse_preco


class Amazon(Scraper):
    loja = "Amazon BR"
    url = ("https://www.amazon.com.br/s?k=memoria+ddr4+16gb&crid=1JFLMY18X2DIE"
           "&sprefix=memoria+ddr4+%2Caps%2C199&ref=nb_sb_ss_ts-doa-p_1_13")

    def parse(self, html: str) -> List[Produto]:
        soup = BeautifulSoup(html, "html.parser")
        out = []
        for c in soup.select('div[data-component-type="s-search-result"][data-asin]'):
            asin = c.get("data-asin")
            h2 = c.find("h2")
            preco_el = c.select_one(".a-price:not(.a-text-price) .a-offscreen")
            if not asin or not h2 or not preco_el:   # sem preço = indisponível/sem oferta
                continue
            preco = parse_preco(preco_el.get_text())
            cheio_el = c.select_one(".a-price.a-text-price .a-offscreen")
            titulo = (h2.get("aria-label") or h2.get_text(" ", strip=True)).replace("Anúncio patrocinado –", "").strip()
            texto = c.get_text(" ", strip=True).lower()
            disp = "indisponível" not in texto and "indisponivel" not in texto
            cheio = parse_preco(cheio_el.get_text()) if cheio_el else None
            if cheio is not None and cheio < preco:   # preço unitário/por kit, não é o cheio
                cheio = None
            cupom_el = c.select_one(".s-coupon-unclipped")
            cupom, sem_cupom = "", None
            if cupom_el and "cupom" in cupom_el.get_text().lower():
                preco, cupom, sem_cupom = aplicar_desconto_cupom(preco, "", cupom_el.get_text(" ", strip=True))
            out.append(Produto(self.loja, titulo, preco, f"https://www.amazon.com.br/dp/{asin}", cheio, disp,
                               cupom=cupom, preco_sem_cupom=sem_cupom))
        return out

    def _coletar(self) -> List[Produto]:
        html = self.fetch()
        soup = BeautifulSoup(html, "html.parser")
        nums = [int(x.get_text(strip=True)) for x in soup.select(".s-pagination-item")
                if x.get_text(strip=True).isdigit()]
        ultima = max(nums) if nums else 1
        return self.paginar(lambda pg: f"{self.url}&page={pg}", html, ultima=ultima)


_MESES = {"janeiro": 1, "fevereiro": 2, "março": 3, "marco": 3, "abril": 4, "maio": 5, "junho": 6,
          "julho": 7, "agosto": 8, "setembro": 9, "outubro": 10, "novembro": 11, "dezembro": 12}


@lru_cache(maxsize=None)   # mesma URL (alerta + Top N) é checada uma vez por rodada
def eh_nacional(url: str) -> bool:
    """Checa a página do produto (só chamada p/ candidatos a alerta/Top).
    Importado se: vendedor 'Amazon Global' ou prazo de entrega > PRAZO_MAX_ENTREGA_DIAS.
    Em caso de erro, retorna False (não alerta; tenta de novo na próxima rodada)."""
    import logging
    import re
    from datetime import date

    import config
    log = logging.getLogger("scraper")
    try:
        s = Amazon()
        soup = BeautifulSoup(s.fetch(url), "html.parser")
        vend = soup.select_one("#sellerProfileTriggerId, #merchant-info")
        vend = vend.get_text(" ", strip=True).lower() if vend else ""
        if "global" in vend:
            log.info("[Amazon BR] %s descartado: vendedor %r (importado)", url, vend)
            return False
        ent = soup.select_one("#mir-layout-DELIVERY_BLOCK")
        txt = ent.get_text(" ", strip=True).lower() if ent else ""
        m = re.search(r"(\d{1,2})(?:\s*-\s*\d{1,2})?\s+de\s+([a-zç]+)", txt)
        if m and m.group(2) in _MESES:
            hoje = date.today()
            alvo = date(hoje.year, _MESES[m.group(2)], int(m.group(1)))
            if alvo < hoje:
                alvo = alvo.replace(year=hoje.year + 1)
            if (alvo - hoje).days > config.PRAZO_MAX_ENTREGA_DIAS:
                log.info("[Amazon BR] %s descartado: entrega em %d dias (importado)", url, (alvo - hoje).days)
                return False
        return True
    except Exception as e:
        log.warning("[Amazon BR] não foi possível verificar origem de %s: %s", url, e)
        return False
