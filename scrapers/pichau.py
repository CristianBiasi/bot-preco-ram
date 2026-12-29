import re
from typing import List

from bs4 import BeautifulSoup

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
        # sem total de páginas no HTML: segue até vir página vazia/repetida
        return self.paginar(lambda pg: self.url if pg == 1 else f"{self.url}&page={pg}")
