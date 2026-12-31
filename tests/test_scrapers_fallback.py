"""Testes unitários do fallback HTTP/1.1, fast-fail em bloqueios WAF e preservação de histórico."""
import os
import sys
from types import SimpleNamespace

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest
from curl_cffi.const import CurlHttpVersion

import scrapers.base as base
import storage
from models import Produto


class _ScraperDummy(base.Scraper):
    loja = "Pichau"
    url = "https://www.pichau.com.br/hardware/memorias"

    def parse(self, html: str):
        if "OK_PRODUTO" in html:
            return [Produto(self.loja, "Memória DDR4 16GB 3200MHz", 799.99,
                            "https://www.pichau.com.br/p1")]
        return []


def test_fast_fail_em_bloqueio_403(monkeypatch):
    """Em HTTP 403 (WAF/Cloudflare), faz apenas 1 GET, sem retries nem fallback."""
    chamadas = []
    monkeypatch.setattr(base.time, "sleep", lambda _: chamadas.append("sleep"))

    s = _ScraperDummy()

    def fake_get(url, **kwargs):
        chamadas.append(("primario", kwargs.get("http_version")))
        return SimpleNamespace(status_code=403, text="Just a moment... Cloudflare")

    s.session = SimpleNamespace(get=fake_get)
    produtos = s.scrape()

    assert produtos == []
    assert s.falhou is True
    assert "Bloqueio WAF/IP (HTTP 403)" in s.motivo
    assert chamadas == [("primario", None)]  # zero sleep, zero retry, zero fallback


def test_fast_fail_em_pagina_desafio_200(monkeypatch):
    """HTML curto com marcador de CAPTCHA mesmo em HTTP 200 faz fast-fail imediato."""
    chamadas = []
    monkeypatch.setattr(base.time, "sleep", lambda _: chamadas.append("sleep"))

    s = _ScraperDummy()
    s.session = SimpleNamespace(
        get=lambda url, **kw: (chamadas.append(1) or SimpleNamespace(status_code=200, text="<html>Robot Check</html>"))
    )
    assert s.scrape() == []
    assert s.falhou is True
    assert "desafio" in s.motivo.lower()
    assert len(chamadas) == 1


def test_fallback_http1_recupera_erro_transitorio(monkeypatch):
    """Quando o método primário (HTTP/2) falha com HTTP 502/timeout, o fallback HTTP/1.1 recupera."""
    monkeypatch.setattr(base.time, "sleep", lambda _: None)
    chamadas = []

    s = _ScraperDummy()

    def fake_primario(url, **kwargs):
        chamadas.append(("primario", kwargs.get("http_version")))
        return SimpleNamespace(status_code=502, text="Bad Gateway")

    s.session = SimpleNamespace(get=fake_primario)

    class FakeFallbackSession:
        def __init__(self, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

        def get(self, url, **kwargs):
            chamadas.append(("fallback", kwargs.get("http_version"), kwargs["headers"].get("Connection")))
            return SimpleNamespace(status_code=200, text="<html>OK_PRODUTO</html>" + " " * 100)

    monkeypatch.setattr(base.requests, "Session", FakeFallbackSession)

    produtos = s.scrape()
    assert len(produtos) == 1
    assert s.falhou is False
    assert chamadas == [
        ("primario", None),
        ("fallback", CurlHttpVersion.V1_1, "close"),
    ]


def test_preserva_historico_quando_loja_falha_inclusive_legado():
    """Se Terabyte falha na rodada 2 e volta na rodada 3 com mesmo preço, status deve ser IGUAL (não NOVO)."""
    tb = Produto("Terabyte", "Memória DDR4 16GB 3200MHz TB", 799.99,
                 "https://www.terabyteshop.com.br/produto/1")
    amz = Produto("Amazon BR", "Memória DDR4 16GB 3200MHz AMZ", 899.00,
                  "https://www.amazon.com.br/dp/B001")

    # Estado legado (float puro, como nos historico.json antigos)
    estado_r1 = {
        tb.url: 799.99,
        amz.url: 899.00,
    }

    # Rodada 2: Terabyte falhou -> Top ao vivo só tem Amazon
    estado_r2 = storage.atualizar_top(estado_r1, [amz], lojas_indisponiveis={"Terabyte"})
    assert tb.url in estado_r2
    assert estado_r2[tb.url]["preco"] == 799.99

    # Rodada 3: Terabyte voltou com o mesmo preço -> deve dar IGUAL (e não NOVO!)
    comp_r3 = storage.comparar_top(estado_r2, [tb, amz])
    assert [(pos, p.loja, st) for pos, p, st, _ in comp_r3] == [
        (1, "Terabyte", "IGUAL"),
        (2, "Amazon BR", "IGUAL"),
    ]

    # Rodada 4: Todas as lojas online e Terabyte saiu de verdade do Top -> agora sim é removida
    estado_r4 = storage.atualizar_top(estado_r2, [amz], lojas_indisponiveis=set())
    assert tb.url not in estado_r4
