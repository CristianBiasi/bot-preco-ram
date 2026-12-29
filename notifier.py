"""Alertas via Telegram Bot API."""
import html
import logging

from curl_cffi import requests

import config
from models import Produto

log = logging.getLogger("notifier")


def formatar(p: Produto, anterior: float = None) -> str:
    linhas = [f"🔥 <b>{html.escape(p.loja)}</b> — {html.escape(p.titulo)}",
              f"💰 <b>R$ {p.preco_pix:.2f}</b> à vista"
              + (f" (cheio R$ {p.preco_cheio:.2f})" if p.preco_cheio else ""),
              f"📦 {p.kit} · {p.tipo}"]
    if anterior:
        linhas.append(f"📉 último alerta: R$ {anterior:.2f}")
    linhas.append(html.escape(p.url))
    return "\n".join(linhas)


def _resumir(titulo: str, limite: int = 70) -> str:
    return titulo if len(titulo) <= limite else titulo[: limite - 1].rstrip() + "…"


_ROTULO = {"NOVO": "🆕 NOVO no Top", "BAIXOU": "📉 BAIXOU", "SUBIU": "📈 SUBIU"}


def formatar_top_mudancas(mudancas: list, indisponiveis: list = None, tamanho_top: int = 5) -> str:
    """Mensagem só com os itens do Top que mudaram (HTML simples)."""
    linhas = [f"🏆 <b>Atualização do Top {tamanho_top} — DDR4 16GB (1x16, desktop)</b>", ""]
    for p, status, antes in mudancas:
        rotulo = _ROTULO[status] + (f" {tamanho_top}" if status == "NOVO" else "")
        preco = (f"R$ {antes:.2f} → <b>R$ {p.preco_pix:.2f}</b>" if antes is not None
                 else f"<b>R$ {p.preco_pix:.2f}</b>")
        linhas.append(f"{rotulo}: {preco} — {html.escape(p.loja)}\n"
                      f'   <a href="{html.escape(p.url, quote=True)}">{html.escape(_resumir(p.titulo))}</a>')
    if indisponiveis:
        linhas += ["", "⚠️ Indisponíveis nesta rodada: " + ", ".join(html.escape(x) for x in indisponiveis)]
    return "\n".join(linhas)

def enviar(texto: str) -> bool:
    if not config.TELEGRAM_TOKEN or not config.CHAT_ID:
        log.error("TELEGRAM_TOKEN/CHAT_ID não definidos; alerta não enviado")
        return False
    try:
        r = requests.post(
            f"https://api.telegram.org/bot{config.TELEGRAM_TOKEN}/sendMessage",
            json={"chat_id": config.CHAT_ID, "text": texto, "parse_mode": "HTML",
                  "disable_web_page_preview": False},
            timeout=config.TIMEOUT)
        if r.status_code != 200:
            log.error("Telegram HTTP %s: %s", r.status_code, r.text[:200])
            return False
        return True
    except Exception as e:
        log.error("Falha ao enviar Telegram: %s", type(e).__name__)  # sem URL: evita vazar token
        return False