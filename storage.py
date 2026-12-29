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

CHAVE_TOP = "top_n"   # {url: preco_pix} do último Top N enviado


def comparar_top(anterior, top: list) -> list:
    """Devolve [(posicao, produto, status, preco_anterior)] só dos itens alterados.
    posicao é 1-based no ranking atual. status: 'NOVO', 'BAIXOU' ou 'SUBIU'.
    Sem estado anterior (1ª execução): todos como 'NOVO'."""
    anterior = anterior or {}
    mudancas = []
    for pos, p in enumerate(top, 1):
        antes = anterior.get(p.url)
        if antes is None:
            mudancas.append((pos, p, "NOVO", None))
        elif abs(antes - p.preco_pix) >= 0.005:
            mudancas.append((pos, p, "BAIXOU" if p.preco_pix < antes else "SUBIU", antes))
    return mudancas
