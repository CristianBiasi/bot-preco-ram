import logging
import re
from typing import List

from bs4 import BeautifulSoup

import config
from models import Produto
from scrapers.base import Scraper, parse_preco


class Pichau(Scraper):
    loja = "Pichau"
    url = "https://www.pichau.com.br/hardware/memorias?tipo_de_memoria=422&sort=price-asc"

    def parse(self, html: str) -> List[Produto]:
        soup = BeautifulSoup(html, "html.parser")
        out = []
        for c in soup.select('a[data-cy="list-product"]'):
            h2 = c.find("h2")
            vista = c.find("div", class_=re.compile(r"price_vista$"))
            if not h2 or not vista:      # sem preço => indisponível
                continue
            total = c.find("div", class_=re.compile(r"price_total$"))
            texto = c.get_text(" ", strip=True).lower()
            disp = not any(k in texto for k in ("indispon", "esgotado", "avise-me"))
            href = c["href"]
            url = href if href.startswith("http") else "https://www.pichau.com.br" + href
            out.append(Produto(self.loja, h2.get_text(" ", strip=True), parse_preco(vista.get_text()),
                               url, parse_preco(total.get_text()) if total else None, disp))
        return out

    def _coletar(self) -> List[Produto]:
        out = self.parse(self.fetch())
        for pg in range(2, config.MAX_PAGINAS + 1):
            try:
                novos = self.parse(self.fetch(f"{self.url}&page={pg}"))
            except Exception as e:
                logging.getLogger("scraper").warning("[Pichau] página %d falhou: %s", pg, e)
                break
            if not novos:
                break
            out += novos
        return out