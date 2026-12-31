"""Normalização de preço e filtros DDR4 16GB."""
import re
import unicodedata
from typing import Optional

import config
from models import Produto

_NAO_RAM = ("placa-mãe", "placa mãe", "placa-mae", "placa mae", "motherboard", "adaptador", "ssd",
            "cartão de memória", "cartao de memoria", "pen drive", "pendrive", "micro sd", "microsd",
            "nvme", "hd ", "processador", "placa de vídeo", "placa de video", "notebook gamer",
            "cabo", "dissipador", "cooler")
_EH_RAM = re.compile(r"mem[óo]ria|\bram\b|dimm|udimm", re.I)
_NOTEBOOK = re.compile(r"so[\s-]?dimm|notebook|laptop|\bnote\b|so\d{2}", re.I)
_SERVIDOR = re.compile(r"\brdimm\b|\becc\b|\blrdmm\b|\blrdimm\b|registrad[ao]|registered|para\s+servidor|\bserver\b", re.I)
_KIT = re.compile(r"(\d)\s*x\s*(\d{1,2})\s*gb", re.I)
_GB = re.compile(r"(\d{1,3})\s*gb", re.I)


def _normalizar_texto(texto: str) -> str:
    """Converte para minúsculas, remove acentos e normaliza espaços (inclusive \\xa0)."""
    sem_acentos = "".join(
        ch for ch in unicodedata.normalize("NFKD", texto or "")
        if not unicodedata.combining(ch)
    )
    return re.sub(r"\s+", " ", sem_acentos.replace("\xa0", " ")).strip().lower()


def normalizar_preco(valor) -> Optional[float]:
    if valor is None:
        return None
    if isinstance(valor, (int, float)):
        return round(float(valor), 2)
    from scrapers.base import parse_preco
    return parse_preco(str(valor))


def detectar_kit(titulo: str) -> Optional[str]:
    """Retorna '1x16gb' / '2x8gb' se totalizar 16GB, senão None."""
    m = _KIT.search(titulo)
    if m:
        n, cap = int(m.group(1)), int(m.group(2))
        if n * cap != 16:
            return None
        return f"{n}x{cap}gb" if (n, cap) in ((1, 16), (2, 8)) else None
    m = _GB.search(titulo)
    if m and int(m.group(1)) == 16:
        return "1x16gb"
    return None


def detectar_marca(titulo: str) -> str:
    t = _normalizar_texto(titulo)
    for nome, termos in config.MARCAS.items():
        if any(re.search(r"(?<![a-z0-9])" + re.escape(x) + r"(?![a-z0-9])", t) for x in termos):
            return nome
    return ""


def eh_possivel_oferta(preco: float, media, dias: int) -> bool:
    """Preco >= QUEDA_OFERTA_PERCENT% abaixo da média histórica (mínimo MIN_DIAS_MEDIA dias de dados)."""
    if not media or dias < config.MIN_DIAS_MEDIA:
        return False
    return preco <= media * (1 - config.QUEDA_OFERTA_PERCENT / 100)


def classificar(p: Produto) -> Optional[Produto]:
    """Devolve o produto classificado (kit/tipo) ou None se não passa nos filtros."""
    t = _normalizar_texto(p.titulo)
    if not p.disponivel or not p.preco_pix or p.preco_pix <= 0:
        return None
    if not _EH_RAM.search(t) or any(x in t for x in _NAO_RAM) or _SERVIDOR.search(t):
        return None
    if "ddr4" not in t.replace(" ", "").replace("-", ""):
        return None
    kit = detectar_kit(t)
    if not kit:
        return None
    tipo = "notebook" if _NOTEBOOK.search(t) else "desktop"
    if config.APENAS_DESKTOP and tipo != "desktop":
        return None
    if config.APENAS_1X16 and kit != "1x16gb":
        return None
    if config.APENAS_FREQUENCIA and not re.search(rf"(?<!\d){config.FREQUENCIA_MHZ}(?!\d)", t):
        return None
    p.kit = kit
    p.tipo = tipo
    p.marca = detectar_marca(p.titulo)
    return p


def deve_alertar(p: Produto, ultimo: Optional[dict]) -> bool:
    """preço <= alvo E (novo OU queda >= R$15 ou 3% sobre o último alerta)."""
    if p.preco_pix > config.PRECO_ALVO:
        return False
    if not ultimo:
        return True
    anterior = ultimo["preco"]
    queda = anterior - p.preco_pix
    return queda >= config.QUEDA_MINIMA_REAIS or queda >= anterior * config.QUEDA_MINIMA_PERCENT / 100