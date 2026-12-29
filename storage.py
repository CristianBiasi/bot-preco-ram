"""Histórico de alertas enviados: {url: {preco, titulo, loja, data}}."""
import json
import os
from datetime import datetime, timezone

import config


def carregar(path: str = None) -> dict:
    path = path or config.HISTORICO_PATH
    if not os.path.exists(path):
        return {}
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        return {}


def salvar(historico: dict, path: str = None) -> None:
    path = path or config.HISTORICO_PATH
    with open(path, "w", encoding="utf-8") as f:
        json.dump(historico, f, ensure_ascii=False, indent=2, sort_keys=True)


def registrar(historico: dict, produto) -> None:
    historico[produto.url] = {
        "preco": produto.preco_pix,
        "titulo": produto.titulo,
        "loja": produto.loja,
        "data": datetime.now(timezone.utc).isoformat(timespec="seconds"),
    }