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


def test_top5_ranking_completo_e_parcial():
    top = [
        _prod(f"Memória DDR4 16GB Modelo {i}", preco=750.0 + i * 10, url=f"https://ex.com/{i}", loja=f"L{i}")
        for i in range(1, 6)
    ]
    # 1ª execução: #1 a #5
    mudancas = storage.comparar_top(None, top)
    msg = notifier.formatar_top_mudancas(mudancas)
    for pos in range(1, 6):
        assert f"#{pos} 🆕" in msg

    # Rodada futura: só #2 baixou e #4 é novo
    anterior = {
        "https://ex.com/1": 760.0,
        "https://ex.com/2": 800.0,  # era 800, agora 770 (BAIXOU)
        "https://ex.com/3": 780.0,
        "https://ex.com/99": 795.0,  # saiu do Top
        "https://ex.com/5": 800.0,
    }
    mudancas_parciais = storage.comparar_top(anterior, top)
    assert [(pos, p.url, st) for pos, p, st, _ in mudancas_parciais] == [
        (2, "https://ex.com/2", "BAIXOU"),
        (4, "https://ex.com/4", "NOVO"),
    ]
    msg_parcial = notifier.formatar_top_mudancas(mudancas_parciais)
    assert "#2 • 📉 BAIXOU: R$ 800.00 → <b>R$ 770.00</b>" in msg_parcial
    assert "#4 🆕 <b>R$ 790.00</b>" in msg_parcial
    assert "#1 " not in msg_parcial
    assert "#3 " not in msg_parcial
    assert "#5 " not in msg_parcial
