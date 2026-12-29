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

## Riscos / fallback mínimo
- **GitHub Actions usa IPs de datacenter**: Amazon, Pichau (Cloudflare) e KaBuM! podem devolver 403/captcha lá mesmo
  funcionando localmente. O bot não quebra (loja vira lista vazia + log `FALHOU`/`0 produtos`).
  Se ocorrer, alternativa mínima só para a loja afetada: runner self-hosted (IP residencial) ou proxy residencial
  via `curl_cffi` (`proxies=`); Playwright só se a loja passar a exigir JS.
- Seletores da Pichau usam classes MUI com hash (casamos pelo sufixo `price_vista`/`price_total`); se mudarem, `0 produtos` aparece no log.
- Amazon mistura anúncios patrocinados; títulos de vendedores terceiros podem ser imprecisos.