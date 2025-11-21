import argparse
import concurrent.futures as cf
import logging
import socket
from typing import Optional, Tuple
from urllib.parse import urlparse

import requests

OK_MIN, OK_MAX = 200, 399

def parse_args():
    p = argparse.ArgumentParser(
        description="Testa acessibilidade de sites e gera TXT com os que respondem."
    )
    p.add_argument("input", help="Arquivo TXT de entrada com um host por linha")
    p.add_argument("output", help="Arquivo TXT de saída com os acessíveis")
    p.add_argument("--workers", type=int, default=50, help="Número de requisições em paralelo (default: 50)")
    p.add_argument("--timeout", type=float, default=10, help="Timeout (s) por requisição (default: 10)")
    p.add_argument("--insecure", action="store_true",
                   help="Ignorar verificação TLS (aceitar certificado inválido)")
    p.add_argument("--verbose", "-v", action="store_true", help="Logs detalhados")
    return p.parse_args()

def normalize_line(line: str) -> Optional[str]:
    s = line.strip()
    if not s or s.startswith("#"):
        return None
    # Remove porta :80 exibida em algumas listas
    if s.endswith(":80"):
        s = s[:-3]
    return s

def host_from_line(s: str) -> str:
    """Extrai somente o host (sem esquema) para registro no output."""
    if s.startswith(("http://", "https://")):
        return urlparse(s).netloc or s
    return s

def build_candidates(s: str):
    """Gera URLs candidatas a testar, preservando a URL original se vier com esquema."""
    if s.startswith(("http://", "https://")):
        yield s
    else:
        # Tenta primeiro HTTPS e depois HTTP
        yield f"https://{s}"
        yield f"http://{s}"

def try_url(session: requests.Session, url: str, timeout: float, verify_tls: bool) -> Tuple[bool, Optional[int], Optional[str]]:
    """HEAD (com fallback pra GET) seguindo redirects; retorna (ok, status, final_url)."""
    try:
        # HEAD primeiro (alguns servidores não suportam; se 405/403/400, tenta GET)
        r = session.head(url, allow_redirects=True, timeout=timeout, verify=verify_tls)
        if OK_MIN <= r.status_code <= OK_MAX:
            return True, r.status_code, r.url
        # Fallback GET leve (stream=True) quando HEAD não ajuda
        r = session.get(url, allow_redirects=True, timeout=timeout, verify=verify_tls, stream=True)
        if OK_MIN <= r.status_code <= OK_MAX:
            return True, r.status_code, r.url
        return False, r.status_code, r.url
    except requests.exceptions.SSLError:
        return False, None, None
    except (requests.exceptions.RequestException, socket.gaierror, socket.timeout):
        return False, None, None

def check_one(line: str, timeout: float, verify_tls: bool, session: requests.Session) -> Tuple[str, bool, Optional[str], Optional[int]]:
    host_label = host_from_line(line)
    for url in build_candidates(line):
        ok, status, final_url = try_url(session, url, timeout, verify_tls)
        if ok:
            return host_label, True, final_url, status
    return host_label, False, None, None

def main():
    args = parse_args()
    logging.basicConfig(
        level=logging.DEBUG if args.verbose else logging.INFO,
        format="%(asctime)s - %(levelname)s - %(message)s"
    )

    with open(args.input, "r", encoding="utf-8") as f:
        raw_lines = f.readlines()

    lines = [normalize_line(l) for l in raw_lines]
    lines = [l for l in lines if l]  # remove vazias/comentários

    sess = requests.Session()
    sess.headers.update({
        "User-Agent": "site-checker/1.0 (+https://example.local)"
    })

    results = []
    with cf.ThreadPoolExecutor(max_workers=args.workers) as ex:
        futures = [ex.submit(check_one, l, args.timeout, not args.insecure, sess) for l in lines]
        for fut in cf.as_completed(futures):
            host, ok, final_url, status = fut.result()
            if ok:
                logging.debug(f"OK {host} -> {final_url} [{status}]")
                results.append(host)
            else:
                logging.debug(f"FAIL {host}")

    # Remove duplicados preservando ordem
    seen = set()
    ok_hosts = []
    for h in results:
        if h not in seen:
            ok_hosts.append(h)
            seen.add(h)

    with open(args.output, "w", encoding="utf-8") as f:
        for h in ok_hosts:
            f.write(f"{h}\n")

    logging.info(f"{len(ok_hosts)} de {len(lines)} sites acessíveis. Salvo em: {args.output}")

if __name__ == "__main__":
    main()
