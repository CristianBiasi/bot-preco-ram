"""Smoke test por loja (rede real): `python tests/test_scrapers.py` ou `pytest -s`."""
import logging
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import pytest

from filters import classificar
from scrapers import TODOS

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")


@pytest.mark.parametrize("cls", TODOS, ids=lambda c: c.loja)
def test_loja(cls):
    produtos = cls().scrape()
    validos = [p for p in (classificar(x) for x in produtos) if p]
    print(f"\n[{cls.loja}] {len(produtos)} itens, {len(validos)} DDR4 16GB em estoque")
    for p in (validos or produtos)[:3]:
        print("   ", p)
    assert isinstance(produtos, list)  # nunca levanta; lista vazia = erro logado


if __name__ == "__main__":
    for cls in TODOS:
        test_loja(cls)