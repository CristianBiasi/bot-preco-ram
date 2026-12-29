from typing import List

from bs4 import BeautifulSoup

from models import Produto
from scrapers.base import Scraper, parse_preco


class Terabyte(Scraper):
    loja = "Terabyte"
    url = "https://www.terabyteshop.com.br/hardware/memorias/ddr4"

    def parse(self, html: str) -> List[Produto]:
        soup = BeautifulSoup(html, "html.parser")
        out = []
        for c in soup.select(".product-item"):
            a = c.select_one("a.product-item__name")
            if not a:
                continue
            titulo = a.get("title") or a.get_text(" ", strip=True)
            pix = c.select_one(".product-item__new-price span")
            texto = c.get_text(" ", strip=True).lower()
            # Esgotado: sem preço ou "Todos vendidos"/"indisponível"
            disponivel = bool(pix) and not any(k in texto for k in ("todos vendidos", "indispon", "esgotado"))
            preco = parse_preco(pix.get_text()) if pix else None
            if preco is None:
                continue
            velho = c.select_one(".product-item__old-price del span")
            juros = c.select_one(".product-item__juros")
            cheio = parse_preco(velho.get_text()) if velho else None
            out.append(Produto(self.loja, titulo, preco, a["href"], cheio, disponivel))
        return out