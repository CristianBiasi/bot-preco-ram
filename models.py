from dataclasses import dataclass, asdict
from typing import Optional


@dataclass
class Produto:
    loja: str
    titulo: str
    preco_pix: float                  # menor preço à vista exibido (Pix quando existir)
    url: str
    preco_cheio: Optional[float] = None   # preço sem desconto / parcelado
    disponivel: bool = True
    kit: str = ""                     # "2x8gb" | "1x16gb"
    tipo: str = ""                    # "desktop" | "notebook"
    marca: str = ""                   # uma das marcas de config.MARCAS (ou vazio)

    def to_dict(self) -> dict:
        return asdict(self)