"""Orquestrador: scrapers -> filtros -> histórico -> Telegram."""
import argparse
import logging
import sys

import config
import filters
import notifier
import storage
from scrapers import TODOS
from scrapers.amazon import eh_nacional


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--dry-run", action="store_true",
                    help="mostra alertas no terminal; não envia Telegram nem grava histórico")
    args = ap.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    log = logging.getLogger("main")

    historico = storage.carregar()
    candidatos = []
    indisponiveis = []
    for cls in TODOS:
        scraper = cls()
        try:
            produtos = scraper.scrape()
        except Exception as e:  # defesa extra
            log.error("[%s] erro inesperado: %s", cls.loja, e)
            produtos = []
            scraper.falhou = True
        if scraper.falhou:
            indisponiveis.append(cls.loja)
            continue
        validos = [p for p in (filters.classificar(x) for x in produtos) if p]
        log.info("[%s] %d extraídos, %d DDR4 16GB em estoque", cls.loja, len(produtos), len(validos))
        if validos:
            log.info("[%s] menor preço: R$ %.2f (%s)", cls.loja, min(p.preco_pix for p in validos),
                     min(validos, key=lambda p: p.preco_pix).titulo[:60])
        candidatos += validos

    alertas = 0
    unicos = {}
    for p in candidatos:   # dedupe por URL (anúncios repetidos), mantém o menor preço
        if p.url not in unicos or p.preco_pix < unicos[p.url].preco_pix:
            unicos[p.url] = p
    ordenados = sorted(unicos.values(), key=lambda x: x.preco_pix)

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

    top_mudou = False
    if config.ENVIAR_TOP_N:
        top = []
        for p in ordenados:   # segue a lista até completar TOP_N, pulando importados da Amazon
            if len(top) >= config.TOP_N:
                break
            if config.APENAS_NACIONAL and p.loja == "Amazon BR" and not eh_nacional(p.url):
                continue
            top.append(p)
        if not top:
            log.warning("Top %d vazio (nenhum produto válido); estado anterior mantido", config.TOP_N)
        else:
            mudancas = storage.comparar_top(historico.get(storage.CHAVE_TOP), top)
            if not mudancas:
                log.info("Top %d sem alterações", config.TOP_N)
                print(f"Top {config.TOP_N} sem alterações") if args.dry_run else None
            else:
                # rodapé de lojas indisponíveis só entra porque a mensagem será realmente enviada
                msg = notifier.formatar_top_mudancas(mudancas, indisponiveis, len(top))
                if args.dry_run:
                    print("\n[DRY-RUN] TOP (apenas alterações)\n" + msg)
                elif notifier.enviar(msg):
                    top_mudou = True
                else:
                    log.error("mensagem Top %d não enviada; estado anterior mantido", config.TOP_N)
            if top_mudou:
                historico[storage.CHAVE_TOP] = {p.url: p.preco_pix for p in top}

    if not args.dry_run and (alertas or top_mudou):
        storage.salvar(historico)
    log.info("fim: %d candidatos, %d alertas (preço alvo R$ %.2f)%s", len(candidatos), alertas,
             config.PRECO_ALVO, " [dry-run]" if args.dry_run else "")
    return 0


if __name__ == "__main__":
    sys.exit(main())