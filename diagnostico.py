import re, sys
from pathlib import Path
from curl_cffi import requests

URLS = {
    "terabyte": "https://www.terabyteshop.com.br/hardware/memorias/ddr4",
    "kabum": "https://www.kabum.com.br/hardware/memoria-ram/ddr-4",
    "pichau": "https://www.pichau.com.br/hardware/memorias?tipo_de_memoria=422&sort=price-asc",
    "amazon": "https://www.amazon.com.br/s?k=memoria+ddr4+16gb&crid=1JFLMY18X2DIE&sprefix=memoria+ddr4+%2Caps%2C199&ref=nb_sb_ss_ts-doa-p_1_13",
}
OUT = Path("tmp"); OUT.mkdir(exist_ok=True)
for nome, url in URLS.items():
    try:
        r = requests.get(url, impersonate="chrome", timeout=30)
        html = r.text
        (OUT / f"{nome}.html").write_text(html, encoding="utf-8")
        low = html.lower()
        bloqueio = [k for k in ("captcha", "cf-chl", "just a moment", "access denied", "robot check", "attention required") if k in low]
        print(f"[{nome}] status={r.status_code} bytes={len(html)} bloqueio={bloqueio}")
        print("   __NEXT_DATA__:", "__NEXT_DATA__" in html, "| ld+json:", len(re.findall(r'application/ld\+json', html)),
              "| 'ddr4' count:", low.count("ddr4"))
    except Exception as e:
        print(f"[{nome}] ERRO {type(e).__name__}: {e}")
