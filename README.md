# RAM Monitor — DDR4 16GB

Monitora Terabyte, KaBuM!, Pichau e Amazon BR (via `curl_cffi`, `impersonate="chrome"`) e avisa no Telegram.

```
pip install -r requirements.txt
python diagnostico.py          # etapa 1: status/HTML bruto em tmp/
python tests/test_scrapers.py  # smoke test por loja
python main.py --dry-run       # não envia Telegram nem grava histórico
```
Env: `TELEGRAM_TOKEN`, `CHAT_ID` (secrets do GitHub), `PRECO_ALVO` (padrão 700), `MAX_PAGINAS`.

## Diagnóstico de rede (2026-12-29, máquina local)
| Loja | HTTP | Dados | Fonte usada |
|---|---|---|---|
| Terabyte | 200 | HTML completo (a palavra "captcha" aparece só em scripts, não há bloqueio) | cards `.product-item` (SSR) |
| KaBuM! | 200 | completo | JSON `__NEXT_DATA__` (`catalogServer.data`, paginado por `?page_number=N`); Pix = `priceWithDiscount` |
| Pichau | 200 | completo | cards SSR `a[data-cy=list-product]` (JSON-LD só tem título/URL, sem preço); `&page=N` |
| Amazon BR | 200 | completo | `div[data-component-type=s-search-result]`; sem preço Pix (preço à vista exibido) |

Nenhuma loja bloqueou `curl_cffi` localmente, então **nenhum fallback (Playwright/API) foi necessário**.

## Riscos / fallback de transporte
- **GitHub Actions usa IPs de datacenter (`ubuntu-latest`)**: Pichau e Terabyte (Cloudflare WAF) podem devolver `HTTP 403` por bloqueio de ASN/IP estrangeiro.
  - Em bloqueios WAF/anti-bot (`403` ou desafio CAPTCHA), o scraper faz **fast-fail imediato** (sem *retries* inúteis nem tentativa de burlar desafio) e informa o status no rodapé do Telegram.
  - Em **falhas transitórias** de transporte (timeout, erro de stream `HTTP/2`, reset TLS ou `HTTP 5xx`), o scraper tenta automaticamente um **segundo método** com nova sessão limpa forçando `HTTP/1.1` (`FALLBACK_HTTP1=1`).
- **Preservação de histórico**: quando uma loja falha na rodada, o Top 5 mostra apenas preços confirmados ao vivo, mas o `historico.json` preserva os últimos preços conhecidos das lojas indisponíveis para não gerar falsos `🆕` quando voltarem.
- Seletores da Pichau usam classes MUI com hash (casamos pelo sufixo `price_vista`/`price_total`); se mudarem, `0 produtos` aparece no log.
- Amazon mistura anúncios patrocinados; títulos de vendedores terceiros podem ser imprecisos.
## Escopo e paginação
- Só **desktop** (exclui SO-DIMM/notebook), só **1x16GB** (exclui kit 2x8) — `APENAS_DESKTOP`, `APENAS_1X16` (env `0` desativa).
- **Compra nacional**: KaBuM!/Terabyte/Pichau são lojas BR. Na Amazon, antes de alertar o bot abre a página do produto e descarta
  vendedor "Amazon Global" ou entrega > `PRAZO_MAX_ENTREGA_DIAS` (20) — o listing não indica importados. Falha na checagem = não alerta.
- **Todas as páginas**: KaBuM! (`page_number=1..total`), Amazon (`page=1..última`), Pichau (`page=N` até vir vazia). Terabyte entrega tudo
  numa página só (91 cards, inclusive esgotados). Teto de segurança `MAX_PAGINAS=60`; página que falha após retries é logada como erro.

## Top N
A cada rodada o bot envia 1 mensagem com os TOP_N (5) menores preços (ENVIAR_TOP_N/TOP_N em config.py ou env), já com filtros e checagem de origem da Amazon; lojas que falharam aparecem no rodapé. Alertas de PRECO_ALVO continuam separados.

O Top N só é enviado quando muda: o último Top fica em `historico.json` (chave `top_n`); a mensagem traz só itens NOVOS/BAIXOU/SUBIU (1ª execução envia todos).
