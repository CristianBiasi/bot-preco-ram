import json
import logging
import re
from typing import List

from models import Produto
from scrapers.base import Scraper, aplicar_desconto_cupom

BASE = "https://www.kabum.com.br/hardware/memoria-ram/ddr-4"
log = logging.getLogger("scraper")


def _iter_stamps(stamps):
    if isinstance(stamps, dict):
        yield stamps
    elif isinstance(stamps, list):
        for s in stamps:
            if isinstance(s, dict):
                yield s


def _extrair_cupom_stamps(stamps):
    """Retorna (codigo, descricao) se houver selo de cupom em stamps."""
    for s in _iter_stamps(stamps):
        titulo = (s.get("title") or s.get("name") or "").strip()
        desc = (s.get("description") or "").strip()
        if "cupom" in titulo.lower() or "cupom" in desc.lower():
            return titulo, desc
    return "", ""


def _precos_item(p: dict):
    """Retorna (preco_pix, preco_cheio) considerando oferta ativa não-Prime em p['offer']."""
    pix = p.get("priceWithDiscount") or p.get("price")
    cheio = p.get("oldPrice") or p.get("price")
    offer = p.get("offer")
    if isinstance(offer, dict) and not offer.get("isPrimeExclusive") and (offer.get("quantityAvailable") or 0) > 0:
        pix_offer = offer.get("priceWithDiscount") or offer.get("price")
        if pix_offer and (not pix or pix_offer < pix):
            pix = pix_offer
    return pix, cheio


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
            pix, cheio = _precos_item(p)
            if not pix:
                continue
            disp = bool(p.get("available")) and (p.get("quantity") or 0) > 0
            preco_pix = float(pix)
            titulo_cupom, desc_cupom = _extrair_cupom_stamps(p.get("stamps"))
            cupom, sem_cupom = "", None
            if titulo_cupom or desc_cupom:
                preco_pix, cupom, sem_cupom = aplicar_desconto_cupom(preco_pix, titulo_cupom, desc_cupom)
            out.append(Produto(
                self.loja, p["name"], preco_pix,
                f"https://www.kabum.com.br/produto/{p['code']}/{p['friendlyName']}",
                float(cheio) if cheio else None, disp,
                cupom=cupom, preco_sem_cupom=sem_cupom))
        return out

    def _descricao_cupom_pdp(self, html: str):
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', html, re.S)
        if not m:
            return "", ""
        pp = json.loads(m.group(1)).get("props", {}).get("pageProps", {})
        prod = pp.get("product") or pp.get("initialProduct") or {}
        if isinstance(prod, str):
            prod = json.loads(prod)
        return _extrair_cupom_stamps(prod.get("stamps"))

    def enriquecer(self, produtos: List[Produto]) -> None:
        """Para candidatos válidos com selo de cupom, busca a regra (% OFF) na página do produto."""
        cache = {}
        for p in produtos:
            if not p.cupom or p.preco_sem_cupom is not None:
                continue
            try:
                if p.url not in cache:
                    cache[p.url] = self._descricao_cupom_pdp(self.fetch(p.url))
                titulo_cupom, desc = cache[p.url]
                if desc:
                    novo, cod, antes = aplicar_desconto_cupom(p.preco_pix, p.cupom or titulo_cupom, desc)
                    p.preco_pix, p.cupom, p.preco_sem_cupom = novo, cod, antes
                    if antes:
                        log.info("[KaBuM!] cupom %s aplicado em %s: R$ %.2f -> R$ %.2f",
                                 p.cupom, p.url, antes, novo)
            except Exception as e:
                log.warning("[KaBuM!] não foi possível detalhar cupom de %s: %s", p.url, e)

    def _coletar(self) -> List[Produto]:
        html = self.fetch()
        total = int(self._dados(html).get("pagination", {}).get("total") or 1)
        return self.paginar(lambda pg: f"{BASE}?page_number={pg}", html, ultima=total)
