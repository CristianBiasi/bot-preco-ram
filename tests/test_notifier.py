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


def test_aplicar_desconto_cupom_kabum_e_amazon():
    from models import Produto
    from scrapers.base import aplicar_desconto_cupom
    from scrapers.kabum import Kabum

    # Exato caso Patriot Viper Elite II 1078362 na KaBuM!: offer 1039.99 + CUPOM KORUJAO 10% OFF -> 935.99
    novo, cod, antes = aplicar_desconto_cupom(
        1039.99,
        "CUPOM KORUJAO",
        "Use o cupom KORUJAO e ganhe 10% OFF neste item, corre que os cupons são limitados.",
    )
    assert novo == 935.99
    assert cod == "KORUJAO"
    assert antes == 1039.99

    # Cupom Amazon em % e em R$
    assert aplicar_desconto_cupom(800.00, "", "Economize 10% com cupom") == (720.00, "10%", 800.00)
    assert aplicar_desconto_cupom(800.00, "", "Economize R$ 50,00 com cupom") == (750.00, "R$ 50.00", 800.00)

    # Formatação no Top 5
    p = Produto("KaBuM!", "Memória RAM Patriot Viper Elite II, 16GB, 3200MHz, DDR4",
                935.99, "https://www.kabum.com.br/produto/1078362/patriot",
                disponivel=True, cupom="KORUJAO", preco_sem_cupom=1039.99)
    msg = notifier.formatar_tops([("Top 5 melhores marcas", [(1, p, "NOVO", None)])], [], 4)
    assert "#1 🆕 <b>R$ 935.99</b> (🎟️ cupom KORUJAO, sem cupom R$ 1039.99) — KaBuM!" in msg

    # Extração KaBuM! de offer.priceWithDiscount + stamps
    html_listagem = (
        '<script id="__NEXT_DATA__" type="application/json">'
        '{"props":{"pageProps":{"data":{"catalogServer":{"data":[{'
        '"code":1078362,"name":"Memória Patriot 16GB DDR4 3200MHz","friendlyName":"patriot",'
        '"price":1179,"oldPrice":1179,"priceWithDiscount":1061.1,"available":true,"quantity":87,'
        '"stamps":{"title":"CUPOM KORUJAO"},'
        '"offer":{"priceWithDiscount":1039.99,"quantityAvailable":87,"isPrimeExclusive":null}'
        '}]}}}}}</script>'
    )
    itens = Kabum().parse(html_listagem)
    assert len(itens) == 1
    assert itens[0].preco_pix == 1039.99
    assert itens[0].cupom == "KORUJAO"

