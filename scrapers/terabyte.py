from typing import List

from bs4 import BeautifulSoup

from models import Produto
from scrapers.base import Scraper, aplicar_desconto_cupom, parse_preco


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
            cheio = parse_preco(velho.get_text()) if velho else None
            cupom_box = c.select_one(".ratings_and_cupoms")
            cupom, sem_cupom = "", None
            if cupom_box and "cupom" in cupom_box.get_text().lower():
                preco, cupom, sem_cupom = aplicar_desconto_cupom(preco, "", cupom_box.get_text(" ", strip=True))
            out.append(Produto(self.loja, titulo, preco, a["href"], cheio, disponivel,
                               cupom=cupom, preco_sem_cupom=sem_cupom))
        return out