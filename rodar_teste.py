import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

import analisar
from datetime import datetime

from prn.registro import Registro, ler_eventos, nova_execucao

RAIZ = Path(__file__).resolve().parent
TODOS = ["S", "R1", "R2", "R3", "R4", "C"]
ORDEM_RECEPTORES = ["C", "R2", "R4", "R1", "R3"]  # receptores sobem antes do sensor

TESTES = {
    "T1": {"nos": ["S", "R1", "R2", "C"], "sensor": ["--leituras", "10"], "desligar": []},
    "T2": {"nos": TODOS, "sensor": ["--leituras", "10"], "desligar": []},
    "T3": {"nos": TODOS, "sensor": ["--leituras", "20", "--pausar-apos", "10"], "desligar": ["R1"]},
    "T4": {"nos": TODOS, "sensor": ["--leituras", "20", "--pausar-apos", "10"], "desligar": ["R2"]},
    "T5": {"nos": TODOS, "sensor": ["--leituras", "20", "--pausar-apos", "10"], "desligar": ["R2", "R4"]},
    "T6": {"nos": TODOS, "sensor": ["--leituras", "10", "--ttl-inicial", "2"], "desligar": []},
    "T7": {"nos": ["S", "R1", "R2", "C"], "sensor": ["--modo", "t7"], "desligar": []},
}


def _iniciar(no, id_execucao, pasta, extras=(), stdin=None):
    saida = open(pasta / "console" / f"{no}.txt", "w", encoding="utf-8")
    proc = subprocess.Popen(
        [sys.executable, str(RAIZ / "no.py"), "--papel", no, "--execucao", id_execucao,
         "--saida", str(pasta), "--config", str(RAIZ / "config.json"), "--sem-cor", *extras],
        stdin=stdin, stdout=saida, stderr=subprocess.STDOUT, cwd=RAIZ)
    saida.close()  # o processo filho já tem sua própria cópia do arquivo
    return proc


def _esperar_acao(pasta, no, acao, timeout):
    limite = time.monotonic() + timeout
    while time.monotonic() < limite:
        if any(e["acao"] == acao for e in ler_eventos(pasta / "logs" / f"{no}.jsonl")):
            return
        time.sleep(0.05)
    raise RuntimeError(f"{no} não registrou '{acao}' em {timeout}s")


def _encerrar(proc):
    if proc.poll() is None:
        proc.terminate()  # SIGTERM: o nó registra no_encerrado e sai
    try:
        proc.wait(timeout=5)
    except subprocess.TimeoutExpired:
        proc.kill()
        proc.wait()


def executar_teste(nome, intervalo=2.0, raiz=RAIZ / "resultados", espera_transito=3.0, espera_final=5.0):
    teste = TESTES[nome]
    id_execucao, pasta = nova_execucao(Path(raiz), nome)
    (pasta / "console").mkdir()
    (pasta / "execucao.json").write_text(json.dumps({
        "teste": nome, "intervalo": intervalo, "nos": teste["nos"],
        "inicio": datetime.now().isoformat(timespec="milliseconds")}), encoding="utf-8")
    orq = Registro("orquestrador", id_execucao, pasta, cor=False)
    processos = {}
    try:
        orq.evento("teste_iniciado", detalhe=f"{nome} intervalo={intervalo}s nos={' '.join(teste['nos'])}")
        for no in ORDEM_RECEPTORES:
            if no in teste["nos"]:
                processos[no] = _iniciar(no, id_execucao, pasta)
                _esperar_acao(pasta, no, "no_iniciado", timeout=5)

        sensor = _iniciar("S", id_execucao, pasta, teste["sensor"] + ["--intervalo", str(intervalo)],
                          stdin=subprocess.PIPE)
        processos["S"] = sensor

        if teste["desligar"]:
            _esperar_acao(pasta, "S", "sensor_pausado", timeout=20 * intervalo + 30)
            time.sleep(espera_transito)  # deixa os pacotes em trânsito chegarem
            for no in teste["desligar"]:
                _encerrar(processos[no])
                orq.evento("no_desligado", detalhe=f"{no} encerrado (código {processos[no].returncode})")
            orq.evento("interrupcao_confirmada", detalhe="desligados: " + " ".join(teste["desligar"]))
            sensor.stdin.write(b"\n")  # retoma o sensor a partir da leitura 11
            sensor.stdin.flush()

        sensor.wait(timeout=20 * intervalo + 60)
        time.sleep(espera_final)  # processa os pacotes pendentes antes de encerrar
        for proc in processos.values():
            _encerrar(proc)
        orq.evento("teste_concluido")
    finally:
        for proc in processos.values():
            if proc.poll() is None:
                proc.kill()
                proc.wait()
            if proc.stdin:
                proc.stdin.close()
        orq.fechar()
    return pasta


def main():
    p = argparse.ArgumentParser(description="Executa os testes T1..T7 da PRN")
    p.add_argument("teste", choices=list(TESTES) + ["todos"])
    p.add_argument("--intervalo", type=float, default=2.0, help="segundos entre leituras (oficial: 2)")
    args = p.parse_args()
    nomes = list(TESTES) if args.teste == "todos" else [args.teste]
    for nome in nomes:
        print(f"== {nome}: executando...", flush=True)
        pasta = executar_teste(nome, intervalo=args.intervalo)
        print(f"   resultados em {pasta}")
        analisar.processar(pasta)


if __name__ == "__main__":
    main()
