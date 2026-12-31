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

CHAVE_TOP = "top_n"                # {url: {"preco": float, "loja": str}} (aceita float legado)
CHAVE_TOP_MARCAS = "top_marcas"    # idem, Top N de marcas
CHAVE_PRECOS = "precos"            # {url: {"AAAA-MM-DD": menor preço do dia}}
CHAVE_OFERTAS = "ofertas"          # {url: preço em que a "possível oferta" foi avisada}

_DOMINIOS_LOJA = {
    "terabyteshop.com.br": "Terabyte",
    "kabum.com.br": "KaBuM!",
    "pichau.com.br": "Pichau",
    "amazon.com.br": "Amazon BR",
}


def _preco_salvo(valor):
    if isinstance(valor, dict):
        return valor.get("preco")
    return valor


def _loja_salva(url: str, valor) -> str:
    if isinstance(valor, dict) and valor.get("loja"):
        return valor["loja"]
    for dom, nome in _DOMINIOS_LOJA.items():
        if dom in url:
            return nome
    return ""


def comparar_top(anterior, top: list) -> list:
    """Devolve [(posicao, produto, status, preco_anterior)] para TODOS os itens do Top.
    posicao é 1-based. status: 'NOVO' (não estava no Top anterior), 'BAIXOU', 'SUBIU' ou 'IGUAL'."""
    anterior = anterior or {}
    itens = []
    for pos, p in enumerate(top, 1):
        antes = _preco_salvo(anterior.get(p.url))
        if antes is None:
            itens.append((pos, p, "NOVO", None))
        elif abs(antes - p.preco_pix) < 0.005:
            itens.append((pos, p, "IGUAL", antes))
        else:
            itens.append((pos, p, "BAIXOU" if p.preco_pix < antes else "SUBIU", antes))
    return itens


def atualizar_top(anterior, top: list, lojas_indisponiveis=None) -> dict:
    """Gera o novo dicionário do Top preservando itens de lojas que falharam nesta rodada."""
    anterior = anterior or {}
    indisp = set(lojas_indisponiveis or ())
    novo = {p.url: {"preco": p.preco_pix, "loja": p.loja} for p in top}
    if indisp:
        for url, val in anterior.items():
            if url not in novo and _loja_salva(url, val) in indisp:
                preco = _preco_salvo(val)
                if preco is not None:
                    novo[url] = {"preco": preco, "loja": _loja_salva(url, val)}
    return novo


def registrar_precos(historico: dict, produtos: list, hoje: str) -> None:
    """Guarda o menor preço do dia por URL e poda dias antigos (DIAS_HISTORICO_PRECO)."""
    precos = historico.setdefault(CHAVE_PRECOS, {})
    for p in produtos:
        dias = precos.setdefault(p.url, {})
        dias[hoje] = min(dias.get(hoje, p.preco_pix), p.preco_pix)
    for url in list(precos):
        dias = precos[url]
        for d in sorted(dias)[:-config.DIAS_HISTORICO_PRECO]:
            del dias[d]


def media_anterior(historico: dict, url: str, hoje: str):
    """(média dos menores preços diários de dias ANTERIORES a hoje, nº de dias) ou (None, 0)."""
    dias = {d: v for d, v in historico.get(CHAVE_PRECOS, {}).get(url, {}).items() if d < hoje}
    if not dias:
        return None, 0
    return sum(dias.values()) / len(dias), len(dias)