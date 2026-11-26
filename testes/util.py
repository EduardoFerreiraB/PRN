import subprocess
import sys
import time
from pathlib import Path

from prn.registro import ler_eventos

RAIZ = Path(__file__).resolve().parent.parent


def iniciar_no(papel, pasta, *extras, stdin=None):
    return subprocess.Popen(
        [sys.executable, str(RAIZ / "no.py"), "--papel", papel, "--execucao", pasta.name,
         "--saida", str(pasta), "--config", str(RAIZ / "config.json"), "--sem-cor", *extras],
        stdin=stdin, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, cwd=RAIZ)


def esperar_evento(pasta, no, acao, quantidade=1, timeout=5.0):
    """Espera até o log do nó ter 'quantidade' eventos com essa ação."""
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        eventos = ler_eventos(Path(pasta) / "logs" / f"{no}.jsonl")
        if sum(e["acao"] == acao for e in eventos) >= quantidade:
            return eventos
        time.sleep(0.02)
    raise AssertionError(f"{no} não registrou {quantidade}x {acao} em {timeout}s")


def acoes(pasta, no):
    return [e["acao"] for e in ler_eventos(Path(pasta) / "logs" / f"{no}.jsonl")]


def encerrar(*processos):
    for p in processos:
        if p.poll() is None:
            p.terminate()
    for p in processos:
        p.wait(timeout=5)
        if p.stderr:
            p.stderr.close()
        if p.stdin:
            p.stdin.close()
