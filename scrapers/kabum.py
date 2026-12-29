import json
import re
from typing import List

import config
from models import Produto
from scrapers.base import Scraper

BASE = "https://www.kabum.com.br/hardware/memoria-ram/ddr-4"


class Kabum(Scraper):
    loja = "KaBuM!"
    url = BASE

    def _dados(self, html: str) -> dict:
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
        if not m:
            raise ValueError("__NEXT_DATA__ ausente")
        return json.loads(m.group(1))["props"]["pageProps"]["data"]["catalogServer"]

    def parse(self, html: str) -> List[Produto]:
        out = []
        for p in self._dados(html).get("data", []):
            pix = p.get("priceWithDiscount") or p.get("price")
            if not pix:
                continue
            disp = bool(p.get("available")) and (p.get("quantity") or 0) > 0
            out.append(Produto(
                self.loja, p["name"], float(pix),
                f"https://www.kabum.com.br/produto/{p['code']}/{p['friendlyName']}",
                float(p["price"]) if p.get("price") else None, disp))
        return out

    def _coletar(self) -> List[Produto]:
        html = self.fetch()
        total = self._dados(html).get("pagination", {}).get("total", 1)
        out = self.parse(html)
        for pg in range(2, min(total, config.MAX_PAGINAS) + 1):
            try:
                out += self.parse(self.fetch(f"{BASE}?page_number={pg}"))
            except Exception as e:  # página extra falhou: mantém o que já temos
                import logging
                logging.getLogger("scraper").warning("[KaBuM!] página %d falhou: %s", pg, e)
                break
        return out