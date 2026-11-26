import json
import threading
from datetime import datetime
from pathlib import Path

CAMPOS_LOG = ("id_execucao", "horario", "no", "acao", "origem", "sequencia",
              "remetente", "proximo", "ttl", "detalhe")

VERDE, AMARELO, VERMELHO, AZUL, NORMAL = "\033[32m", "\033[33m", "\033[31m", "\033[36m", "\033[0m"


def _cor_da_acao(acao):
    if acao in ("entrega_unica", "envio_aceito", "leitura_gerada"):
        return VERDE
    if acao in ("duplicata", "descarte_duplicata"):
        return AMARELO
    if acao.startswith("descarte") or "erro" in acao:
        return VERMELHO
    return AZUL


def nova_execucao(raiz, prefixo):
    base = f"{prefixo}_{datetime.now().strftime('%Y%m%d-%H%M%S')}"
    id_execucao, n = base, 1
    while True:
        pasta = Path(raiz) / id_execucao
        try:
            (pasta / "logs").mkdir(parents=True, exist_ok=False)
            return id_execucao, pasta
        except FileExistsError:
            n += 1
            id_execucao = f"{base}-{n}"


class Registro:
    def __init__(self, no, id_execucao, pasta, cor=True):
        self.no = no
        self.id_execucao = id_execucao
        self.cor = cor
        self._trava = threading.RLock()  # reentrante: sensor usa duas threads e o Ctrl+C pode chegar no meio de um registro
        logs = Path(pasta) / "logs"
        logs.mkdir(parents=True, exist_ok=True)
        self.arquivo = open(logs / f"{no}.jsonl", "a", encoding="utf-8")

    def evento(self, acao, origem=None, sequencia=None, remetente=None,
               proximo=None, ttl=None, detalhe=None):
        ev = {"id_execucao": self.id_execucao,
              "horario": datetime.now().isoformat(timespec="milliseconds"),
              "no": self.no, "acao": acao, "origem": origem, "sequencia": sequencia,
              "remetente": remetente, "proximo": proximo, "ttl": ttl, "detalhe": detalhe}
        with self._trava:
            self.arquivo.write(json.dumps(ev, ensure_ascii=False) + "\n")
            self.arquivo.flush()  # grava na hora: o processo pode ser derrubado a qualquer momento
            self._imprimir(ev)
        return ev

    def fechar(self):
        self.arquivo.close()

    def _imprimir(self, ev):
        partes = [ev["horario"][11:], f"{self.no:<3}", ev["acao"]]
        if ev["sequencia"] is not None:
            partes.append(f"#{ev['sequencia']}")
        if ev["remetente"]:
            partes.append(f"← {ev['remetente']}")
        if ev["proximo"]:
            partes.append(f"→ {ev['proximo']}")
        if ev["ttl"] is not None:
            partes.append(f"ttl={ev['ttl']}")
        if ev["detalhe"]:
            partes.append(f"({ev['detalhe']})")
        linha = " ".join(partes)
        if self.cor:
            linha = _cor_da_acao(ev["acao"]) + linha + NORMAL
        print(linha, flush=True)


def ler_eventos(caminho):
    caminho = Path(caminho)
    if not caminho.exists():
        return []
    with open(caminho, encoding="utf-8") as f:
        return [json.loads(linha) for linha in f if linha.strip()]
