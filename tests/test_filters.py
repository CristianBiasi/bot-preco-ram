"""Testes unitários de filtros e ranking do Top 5 (sem rede)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

import filters
import notifier
import storage
from models import Produto


def _prod(titulo: str, preco: float = 800.0, url: str = "https://ex.com/p", loja: str = "Loja") -> Produto:
    return Produto(loja=loja, titulo=titulo, preco_pix=preco, url=url, disponivel=True)


@pytest.mark.parametrize("titulo", [
    "MEMÓRIA NOTE 16GB DDR4 3200 MHZ NETCORE NET416384SO16LV",
    "MEMÓRIA\xa0NOTE\xa016GB\xa0DDR4\xa03200\xa0MHZ\xa0NETCORE\xa0NET416384SO16LV",
    "KTL-TS429D8/16G - Memória de 16GB RDIMM DDR4 2933Mhz 1,2V 2Rx8 para servidor",
    "Memória para Note 16GB DDR4 2666MHz",
    "Memória P/ Note 16GB DDR4 3200MHz",
    "Memória RAM 16GB DDR4 3200MHz ECC para Servidor",
    "Memória 16GB DDR4 LRDIMM 2933MHz Registrada",
    "Memória 16GB DDR4 3200MHz Registered Server",
    "Memória 16GB DDR4 3200MHz SO-DIMM",
    "Memória 16GB DDR4 3200MHz (2x8GB) Desktop",
])
def test_filtros_descartam_indesejados(titulo):
    assert filters.classificar(_prod(titulo)) is None


def test_filtro_aceita_desktop_1x16():
    p = filters.classificar(_prod("Memória DDR4 Rise Mode Z Series, 16GB, 3200MHz, Preto, RM-D4-16G-3200Z"))
    assert p is not None
    assert p.tipo == "desktop"
    assert p.kit == "1x16gb"


def test_somente_3200mhz():
    ok = _prod("Memória Kingston Fury 16GB DDR4 3200MHz CL16")
    assert filters.classificar(ok) is not None
    assert filters.classificar(_prod("Memória DDR4 16GB 3200 Mhz Preto")) is not None
    assert filters.classificar(_prod("Memória Corsair 16GB DDR4 CMK16GX4M1E3200C16")) is not None
    for t in ("Memória Crucial 16GB DDR4 2400 MHz", "Memória 16GB DDR4 2666MHz", "Memória 16GB DDR4 3600MHz",
              "Memória 16GB DDR4 sem frequencia"):
        assert filters.classificar(_prod(t)) is None


@pytest.mark.parametrize("titulo,marca", [
    ("Memória Kingston Fury Beast 16GB DDR4 3200MHz", "Kingston"),
    ("Memória RAM Corsair Vengeance LPX 16GB DDR4 3200MHz", "Corsair"),
    ("Memória XPG Spectrix D35G, 16GB, DDR4 3200 Mhz", "XPG"),
    ("Memória G.Skill Ripjaws V 16GB DDR4 3200MHz", "G.Skill"),
    ("Memória Crucial 16GB DDR4 3200MHz", "Crucial"),
    ("Memória TeamGroup T-Force Vulcan 16GB DDR4 3200MHz", "TeamGroup"),
    ("Memória GeIL Orion 16GB DDR4 3200MHz", "GeIL"),
    ("Memória Patriot Viper Steel 16GB DDR4 3200MHz", "Patriot"),
    ("Memória Rise Mode Z 16GB DDR4 3200MHz", ""),
])
def test_marcas(titulo, marca):
    p = filters.classificar(_prod(titulo))
    assert p is not None and p.marca == marca


def test_top_sempre_completo_com_posicao_e_status():
    top = [_prod(f"Memória DDR4 16GB 3200MHz Modelo {i}", preco=750.0 + i * 10,
                 url=f"https://ex.com/{i}", loja=f"L{i}") for i in range(1, 6)]
    anterior = {"https://ex.com/1": 760.0, "https://ex.com/2": 800.0, "https://ex.com/3": 780.0,
                "https://ex.com/99": 795.0, "https://ex.com/5": 790.0}
    itens = storage.comparar_top(anterior, top)
    assert [(pos, st) for pos, _, st, _ in itens] == [
        (1, "IGUAL"), (2, "BAIXOU"), (3, "IGUAL"), (4, "NOVO"), (5, "SUBIU")]
    msg = notifier.formatar_tops([("Top 5 menores preços", itens)], ["Pichau (HTTP 403)"], 4)
    for pos in range(1, 6):          # todas as 5 posições aparecem sempre
        assert f"#{pos} " in msg
    assert "#2 • 📉 BAIXOU: R$ 800.00 → <b>R$ 770.00</b>" in msg
    assert "#4 🆕 <b>R$ 790.00</b>" in msg
    assert "#5 • 📈 SUBIU: R$ 790.00 → <b>R$ 800.00</b>" in msg
    assert "3/4 lojas acessadas — Indisponíveis nesta rodada: Pichau (HTTP 403)" in msg
    ok = notifier.formatar_tops([("Top", itens)], [], 4)
    assert "✅ Todas as lojas acessadas (4/4)" in ok
    parcial = notifier.formatar_tops([("Top", itens)], [], 4, ["KaBuM! (2 pág.)"])
    assert "Cobertura parcial" in parcial and "KaBuM! (2 pág.)" in parcial
    # 1ª execução: todos NOVO
    assert all(st == "NOVO" for _, _, st, _ in storage.comparar_top(None, top))


def test_media_e_possivel_oferta():
    h = {}
    p = _prod("Memória DDR4 16GB 3200MHz", preco=700.0, url="u")
    for dia, preco in (("2026-12-27", 700.0), ("2026-12-28", 710.0), ("2026-12-29", 690.0)):
        p.preco_pix = preco
        storage.registrar_precos(h, [p], dia)
    media, dias = storage.media_anterior(h, "u", "2026-12-30")
    assert dias == 3 and abs(media - 700.0) < 0.01
    assert filters.eh_possivel_oferta(650.0, media, dias)       # -7,1%
    assert filters.eh_possivel_oferta(600.0, media, dias)
    assert not filters.eh_possivel_oferta(680.0, media, dias)   # queda pequena
    assert not filters.eh_possivel_oferta(600.0, media, 2)      # histórico insuficiente
    # menor preço do dia é o que vale
    p.preco_pix = 650.0
    storage.registrar_precos(h, [p], "2026-12-30")
    p.preco_pix = 700.0
    storage.registrar_precos(h, [p], "2026-12-30")
    assert h["precos"]["u"]["2026-12-30"] == 650.0
    msg = notifier.formatar_ofertas([(p, media, dias)])
    assert "Possível oferta" in msg and "média R$ 700.00" in msg