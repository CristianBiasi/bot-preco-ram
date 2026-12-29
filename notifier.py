"""Alertas via Telegram Bot API."""
import html
import logging
import re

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


_ROTULO = {"NOVO": "🆕", "BAIXOU": "📉 BAIXOU", "SUBIU": "📈 SUBIU"}


def formatar_top_mudancas(mudancas: list, indisponiveis: list = None, tamanho_top: int = 5) -> str:
    """Mensagem só com os itens do Top que mudaram, mantendo a posição real (#1..#N)."""
    linhas = [f"🏆 <b>Top {tamanho_top} — DDR4 16GB (1x16, desktop)</b>", ""]
    for pos, p, status, antes in mudancas:
        if status == "NOVO":
            cabecalho = f"#{pos} 🆕 <b>R$ {p.preco_pix:.2f}</b> — {html.escape(p.loja)}"
        else:
            cabecalho = (f"#{pos} • {_ROTULO[status]}: R$ {antes:.2f} → "
                         f"<b>R$ {p.preco_pix:.2f}</b> — {html.escape(p.loja)}")
        linhas.append(f"{cabecalho}\n"
                      f'   <a href="{html.escape(p.url, quote=True)}">{html.escape(_resumir(p.titulo))}</a>')
    if indisponiveis:
        linhas += ["", "⚠️ Indisponíveis nesta rodada: " + ", ".join(html.escape(x) for x in indisponiveis)]
    return "\n".join(linhas)

def sanitizar_token(raw: str) -> str:
    """Remove espaços, quebras de linha, aspas externas e prefixo 'bot' acidental."""
    t = (raw or "").strip()
    if len(t) >= 2 and t[0] == t[-1] and t[0] in ('"', "'"):
        t = t[1:-1].strip()
    t = re.sub(r"^bot(?=\d)", "", t, flags=re.I)
    return t.strip().strip("/")


def montar_url(token: str) -> str:
    """Monta a URL oficial da Bot API do Telegram."""
    return f"https://api.telegram.org/bot{sanitizar_token(token)}/sendMessage"


def _diagnostico_token(raw: str) -> str:
    """Retorna apenas metadados seguros do token (nunca o valor real)."""
    raw = raw or ""
    san = sanitizar_token(raw)
    tem_espacos = any(ch.isspace() for ch in raw)
    comeca_bot = bool(re.match(r"^\s*['\"]?bot", raw, flags=re.I))
    tem_aspas = bool(raw.strip()) and (raw.strip()[0] in ('"', "'") or raw.strip()[-1] in ('"', "'"))
    return (f"vazio={not bool(san)} len_raw={len(raw)} len={len(san)} "
            f"tem_dois_pontos={':' in san} comeca_bot={comeca_bot} "
            f"tem_espacos={tem_espacos} tem_aspas={tem_aspas}")


def enviar(texto: str) -> bool:
    raw_token = config.TELEGRAM_TOKEN
    token = sanitizar_token(raw_token)
    chat_id = (config.CHAT_ID or "").strip().strip('"').strip("'").strip()
    if not token or not chat_id:
        log.error("TELEGRAM_TOKEN/CHAT_ID não definidos; alerta não enviado (%s, chat_id_vazio=%s)",
                  _diagnostico_token(raw_token), not bool(chat_id))
        return False
    url = montar_url(token)
    try:
        r = requests.post(
            url,
            json={"chat_id": chat_id, "text": texto, "parse_mode": "HTML",
                  "disable_web_page_preview": False},
            timeout=config.TIMEOUT)
        if r.status_code != 200:
            log.error("Telegram HTTP %s: %s | token_info: %s | chat_id_len=%d",
                      r.status_code, r.text[:200], _diagnostico_token(raw_token), len(chat_id))
            return False
        return True
    except Exception as e:
        log.error("Falha ao enviar Telegram: %s | token_info: %s",
                  type(e).__name__, _diagnostico_token(raw_token))  # sem URL: evita vazar token
        return False