"""Testes unitários rápidos do notifier (sem rede)."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

import notifier


@pytest.mark.parametrize("raw,esperado", [
    ("123456:ABC-DEF", "https://api.telegram.org/bot123456:ABC-DEF/sendMessage"),
    ("  123456:ABC-DEF\n", "https://api.telegram.org/bot123456:ABC-DEF/sendMessage"),
    ('"123456:ABC-DEF"', "https://api.telegram.org/bot123456:ABC-DEF/sendMessage"),
    ("'123456:ABC-DEF'", "https://api.telegram.org/bot123456:ABC-DEF/sendMessage"),
    ("bot123456:ABC-DEF", "https://api.telegram.org/bot123456:ABC-DEF/sendMessage"),
    ("BOT123456:ABC-DEF/", "https://api.telegram.org/bot123456:ABC-DEF/sendMessage"),
    (' "bot123456:ABC-DEF" \n', "https://api.telegram.org/bot123456:ABC-DEF/sendMessage"),
])
def test_montar_url(raw, esperado):
    assert notifier.montar_url(raw) == esperado


def test_diagnostico_nao_vaza_token():
    segredo = "123456:SUPER_SEGREDO_XYZ"
    info = notifier._diagnostico_token(f' "bot{segredo}" ')
    assert segredo not in info
    assert "123456" not in info
    assert "SUPER_SEGREDO" not in info
    assert "tem_dois_pontos=True" in info
    assert "comeca_bot=True" in info
    assert "tem_aspas=True" in info
    assert "tem_espacos=True" in info
