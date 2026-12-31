"""Orquestrador: scrapers -> filtros -> histórico -> Telegram."""
import argparse
import logging
import sys
from datetime import datetime, timezone

import config
import filters
import notifier
import storage
from scrapers import TODOS
from scrapers.amazon import eh_nacional


def _selecionar(ordenados, n, predicado=None):
    """Primeiros N (já ordenados por preço) que passam no predicado, pulando importados da Amazon."""
    out = []
    for p in ordenados:
        if len(out) >= n:
            break
        if predicado and not predicado(p):
            continue
        if config.APENAS_NACIONAL and p.loja == "Amazon BR" and not eh_nacional(p.url):
            continue
        out.append(p)
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="mostra mensagens no terminal; não envia Telegram nem grava histórico")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log = logging.getLogger("main")
    hoje = datetime.now(timezone.utc).date().isoformat()

    historico = storage.carregar()
    candidatos = []
    indisponiveis = []
    lojas_falhas = set()
    parciais = []
    for cls in TODOS:
        scraper = cls()
        try:
            produtos = scraper.scrape()
        except Exception as e:  # defesa extra
            log.error("[%s] erro inesperado: %s", cls.loja, e)
            produtos = []
            scraper.falhou = True
        if scraper.falhou:
            lojas_falhas.add(cls.loja)
            indisponiveis.append(f"{cls.loja} ({scraper.motivo})" if scraper.motivo else cls.loja)
            continue
        if scraper.paginas_falhas:
            parciais.append(f"{cls.loja} ({scraper.paginas_falhas} pág.)")
        validos = [p for p in (filters.classificar(x) for x in produtos) if p]
        scraper.enriquecer(validos)
        log.info("[%s] %d extraídos, %d válidos (DDR4 16GB %s)", cls.loja, len(produtos), len(validos),
                 f"{config.FREQUENCIA_MHZ}MHz" if config.APENAS_FREQUENCIA else "")
        if validos:
            log.info("[%s] menor preço: R$ %.2f (%s)", cls.loja, min(p.preco_pix for p in validos),
                     min(validos, key=lambda p: p.preco_pix).titulo[:60])
        candidatos += validos

    unicos = {}
    for p in candidatos:   # dedupe por URL (anúncios repetidos), mantém o menor preço
        if p.url not in unicos or p.preco_pix < unicos[p.url].preco_pix:
            unicos[p.url] = p
    ordenados = sorted(unicos.values(), key=lambda x: x.preco_pix)

    # --- 1) Alertas de PRECO_ALVO ---
    alertas = 0
    for p in ordenados:
        ultimo = historico.get(p.url)
        if not filters.deve_alertar(p, ultimo):
            continue
        if config.APENAS_NACIONAL and p.loja == "Amazon BR" and not eh_nacional(p.url):
            continue
        alertas += 1
        msg = notifier.formatar(p, ultimo["preco"] if ultimo else None)
        if args.dry_run:
            print("\n[DRY-RUN] ALERTA\n" + msg)
        elif notifier.enviar(msg):
            storage.registrar(historico, p)
        else:
            log.error("alerta não enviado (%s); histórico não atualizado", p.url)

    # --- 2) Possíveis ofertas (queda forte vs. média histórica) ---
    if config.ENVIAR_OFERTAS:
        ofertas_estado = historico.setdefault(storage.CHAVE_OFERTAS, {})
        novas = []
        for p in ordenados:
            media, dias = storage.media_anterior(historico, p.url, hoje)
            if not filters.eh_possivel_oferta(p.preco_pix, media, dias):
                ofertas_estado.pop(p.url, None)   # voltou ao normal: pode alertar de novo no futuro
                continue
            ja = ofertas_estado.get(p.url)
            if ja is not None and p.preco_pix >= ja * 0.97:
                continue   # já avisado nesse patamar
            if config.APENAS_NACIONAL and p.loja == "Amazon BR" and not eh_nacional(p.url):
                continue
            novas.append((p, media, dias))
        if novas:
            msg = notifier.formatar_ofertas(novas)
            if args.dry_run:
                print("\n[DRY-RUN] POSSÍVEIS OFERTAS\n" + msg)
            elif notifier.enviar(msg):
                for p, _, _ in novas:
                    ofertas_estado[p.url] = p.preco_pix
            else:
                log.error("mensagem de ofertas não enviada")

    # --- 3) Top N (geral + marcas), sempre completo a cada rodada ---
    top_enviado = False
    if config.ENVIAR_TOP_N:
        top_geral = _selecionar(ordenados, config.TOP_N)
        top_marcas = _selecionar(ordenados, config.TOP_N, lambda p: bool(p.marca))
        if not top_geral:
            log.warning("Top %d vazio (nenhum produto válido); estado anterior mantido", config.TOP_N)
            msg = notifier.formatar_tops([("Top menores preços", [])], indisponiveis, len(TODOS), parciais)
            if args.dry_run:
                print("\n[DRY-RUN] TOP (vazio)\n" + msg)
            else:
                notifier.enviar(msg)   # avisa o status das lojas; estado do Top não é alterado
        else:
            secoes = [
                (f"Top {len(top_geral)} menores preços", storage.comparar_top(
                    historico.get(storage.CHAVE_TOP), top_geral)),
                (f"Top {config.TOP_N} melhores marcas ({', '.join(config.MARCAS_NOMES)})", storage.comparar_top(
                    historico.get(storage.CHAVE_TOP_MARCAS), top_marcas)),
            ]
            msg = notifier.formatar_tops(secoes, indisponiveis, len(TODOS), parciais)
            if args.dry_run:
                print("\n[DRY-RUN] TOP\n" + msg)
            elif notifier.enviar(msg):
                top_enviado = True
                historico[storage.CHAVE_TOP] = storage.atualizar_top(
                    historico.get(storage.CHAVE_TOP), top_geral, lojas_falhas)
                historico[storage.CHAVE_TOP_MARCAS] = storage.atualizar_top(
                    historico.get(storage.CHAVE_TOP_MARCAS), top_marcas, lojas_falhas)
            else:
                log.error("mensagem Top não enviada; estado anterior mantido")

    if not args.dry_run:
        storage.registrar_precos(historico, ordenados, hoje)
        storage.salvar(historico)
    log.info("fim: %d candidatos, %d alertas (preço alvo R$ %.2f)%s", len(candidatos), alertas,
             config.PRECO_ALVO, " [dry-run]" if args.dry_run else "")
    return 0


if __name__ == "__main__":
    sys.exit(main())
