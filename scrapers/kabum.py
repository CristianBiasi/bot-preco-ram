import json
import re
from typing import List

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
        total = int(self._dados(html).get("pagination", {}).get("total") or 1)
        return self.paginar(lambda pg: f"{BASE}?page_number={pg}", html, ultima=total)
