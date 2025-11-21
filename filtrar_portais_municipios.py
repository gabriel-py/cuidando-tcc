#!/usr/bin/env python3
import argparse
import re
from typing import Optional

SUFIXO = ".portaltp.com.br"

# Prefixos que NÃO são portais da Prefeitura (executivo municipal)
EXCLUI_PREFIXOS = [
    # câmaras
    "cm", "cms", "cmpresidentekennedv", "cmpresidentekennedyes",
    # autarquias/serviços/prev
    "saae", "saee", "ipsm", "ips", "iprev", "prev",
    "ipasa", "ipasic", "ipasjm", "ipasli", "ipasma",
    # portais genéricos
    "portaltransparenciacamarajm", "portaltransparenciacasadecultura",
    "portaltransparenciacreser", "portaltransparenciadaejm",
    "portaltransparenciajm", "portaltransparencia", "portalba", "bemvindo",
    # organizações não-municipais comuns
    "cosems", "consorcio", "cointer", "gre", "funasg", "defensoriapublica",
    # utilitários
    "www",
]

RE_SUBDOM = re.compile(r"^[a-z0-9-]+-[a-z]{2}$")  # cidade-uf
RE_PORTA  = re.compile(r":\d+$")
RE_SCHEME = re.compile(r"^https?://", re.I)

def normalizar_host(linha: str) -> Optional[str]:
    s = linha.strip().lower()
    if not s or s.startswith("#"):
        return None
    s = RE_SCHEME.sub("", s)             # remove http(s)://
    s = s.split("/", 1)[0]               # remove path
    s = RE_PORTA.sub("", s)              # remove :80 etc
    if s.startswith("www."):
        s = s[4:]
    return s or None

def extrair_subdominimo(host: str) -> Optional[str]:
    # host deve terminar com .portaltp.com.br
    if not host.endswith(SUFIXO):
        return None
    # remove o sufixo incluindo o ponto
    sub = host[: -len(SUFIXO)]
    if sub.endswith("."):
        sub = sub[:-1]
    # precisa ser APENAS <sub>, sem outro ponto (ex.: nada de "algo.cidade-uf")
    if "." in sub or not sub:
        return None
    return sub

def eh_portal_municipal_sub(sub: str) -> bool:
    # formato cidade-uf
    if not RE_SUBDOM.match(sub):
        return False
    # punycode e afins
    if sub.startswith("xn--"):
        return False
    # filtra prefixos indesejados
    for p in EXCLUI_PREFIXOS:
        if sub.startswith(p):
            return False
    # heurística: evita números no nome da cidade (antes do -uf)
    cidade = sub.rsplit("-", 1)[0]
    if any(ch.isdigit() for ch in cidade):
        return False
    return True

def processar(entrada: str, saida: str):
    vistos = set()
    resultado = []

    with open(entrada, "r", encoding="utf-8") as f:
        for linha in f:
            host = normalizar_host(linha)
            if not host:
                continue
            sub = extrair_subdominimo(host)
            if not sub:
                continue
            if eh_portal_municipal_sub(sub):
                if sub not in vistos:
                    vistos.add(sub)
                    # saída pedida: uma cidade por linha (cidade-uf)
                    resultado.append(sub)

    with open(saida, "w", encoding="utf-8") as f:
        f.write("\n".join(resultado))

def main():
    ap = argparse.ArgumentParser(
        description="Filtra apenas portais municipais (cidade-uf.portaltp.com.br) e escreve uma cidade por linha."
    )
    ap.add_argument("input", help="Arquivo TXT de entrada (um host por linha)")
    ap.add_argument("output", help="Arquivo TXT de saída")
    args = ap.parse_args()
    processar(args.input, args.output)

if __name__ == "__main__":
    main()
