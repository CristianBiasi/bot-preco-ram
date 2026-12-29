from typing import List

from bs4 import BeautifulSoup

from models import Produto
from scrapers.base import Scraper, parse_preco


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
            if not asin or not h2 or not preco_el:   # sem preÃ§o = indisponÃ­vel/sem oferta
                continue
            preco = parse_preco(preco_el.get_text())
            cheio_el = c.select_one(".a-price.a-text-price .a-offscreen")
            titulo = (h2.get("aria-label") or h2.get_text(" ", strip=True)).replace("Anúncio patrocinado –", "").strip()
            texto = c.get_text(" ", strip=True).lower()
            disp = "indisponÃ­vel" not in texto and "indisponivel" not in texto
            cheio = parse_preco(cheio_el.get_text()) if cheio_el else None
            if cheio is not None and cheio < preco:   # preço unitário/por kit, não é o cheio
                cheio = None
            out.append(Produto(self.loja, titulo, preco, f"https://www.amazon.com.br/dp/{asin}", cheio, disp))
        return out
