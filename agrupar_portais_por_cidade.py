#!/usr/bin/env python3
import argparse
import re
from collections import defaultdict
from typing import Dict, List, Optional

PREFIXOS = [
    "portaltransparenciacamarajm",
    "portaltransparenciacasadecultura",
    "portaltransparenciacreser",
    "portaltransparenciadaejm",
    "portaltransparenciajm",
    "portaltransparencia",
    "cmpresidentekennedv",
    "cmpresidentekennedyes",
    "portalba",
    "bemvindo",
    "saae", "ipsm", "ips", "iprev", "prev",
    "ipasa", "ipasic", "ipasjm", "ipasli", "ipasma",
    "cm", "cms",
    "www",
]

UF_RE = re.compile(r"-([a-z]{2})$", re.IGNORECASE)
MULTI_DASH_RE = re.compile(r"-+")
PORT_SUFFIX_RE = re.compile(r":\d+$")

def normalizar_host(host: str) -> Optional[str]:
    s = host.strip()
    if not s or s.startswith("#"):
        return None
    s = s.lower()
    s = s.removeprefix("http://").removeprefix("https://")
    s = s.split("/", 1)[0]
    s = PORT_SUFFIX_RE.sub("", s)
    return s

def extrair_label_base(host: str) -> Optional[str]:
    partes = host.split(".")
    if len(partes) < 3:
        return None
    candidatos = [partes[0]]
    if partes[0] == "www":
        candidatos.extend(partes[1:])
    for lbl in candidatos:
        lbl_norm = MULTI_DASH_RE.sub("-", lbl)
        if UF_RE.search(lbl_norm):
            return lbl_norm
    return MULTI_DASH_RE.sub("-", partes[0])

def remover_prefixo(base_sem_uf: str) -> str:
    for p in sorted(PREFIXOS, key=len, reverse=True):
        if base_sem_uf.startswith(p):
            return base_sem_uf[len(p):]
    return base_sem_uf

def extrair_cidade(host: str) -> Optional[str]:
    lbl = extrair_label_base(host)
    if not lbl:
        return None
    m = UF_RE.search(lbl)
    base = lbl[:m.start()] if m else lbl
    base = base.strip("-")
    cidade = remover_prefixo(base).strip("-")
    return cidade or base

def agrupar_por_cidade(hosts: List[str]) -> Dict[str, List[str]]:
    grupos: Dict[str, List[str]] = defaultdict(list)
    for h in hosts:
        norm = normalizar_host(h)
        if not norm:
            continue
        cidade = extrair_cidade(norm) or "_desconhecido"
        grupos[cidade].append(h.strip())

    # dedup preservando ordem
    for k, lst in grupos.items():
        seen = set()
        dedup = []
        for item in lst:
            if item not in seen:
                seen.add(item)
                dedup.append(item)
        grupos[k] = dedup
    return grupos

def main():
    ap = argparse.ArgumentParser(
        description="Agrupa domínios *.portaltp.com.br por cidade e escreve blocos sem cabeçalho, separados por linha em branco."
    )
    ap.add_argument("input", help="Arquivo TXT de entrada (um domínio por linha)")
    ap.add_argument("output", help="Arquivo TXT de saída (agrupado, sem cabeçalho)")
    args = ap.parse_args()

    with open(args.input, "r", encoding="utf-8") as f:
        linhas = f.readlines()

    grupos = agrupar_por_cidade(linhas)
    cidades = sorted(grupos.keys())

    with open(args.output, "w", encoding="utf-8") as out:
        for i, cidade in enumerate(cidades):
            for host in grupos[cidade]:
                out.write(f"{host}\n")
            if i < len(cidades) - 1:
                out.write("\n")  # separa grupos

if __name__ == "__main__":
    main()
