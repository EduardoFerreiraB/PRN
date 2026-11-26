import csv
from datetime import datetime
from pathlib import Path

from prn.pacote import campos_legiveis, validar

COLUNAS = ["id_execucao", "horario", "origem", "sequencia", "temperatura_c",
           "ttl_recebido", "ultimo_retransmissor"]


def decidir(dados, remetente, recebe_de, entregues):
    if remetente not in recebe_de:
        return "descarte_remetente", None, f"remetente {remetente} não permitido"
    pacote, motivo = validar(dados)
    if pacote is None:
        return "descarte_formato", None, motivo
    if (pacote["origem"], pacote["sequencia"]) in entregues:
        return "duplicata", pacote, None
    return "entrega_unica", pacote, None


def _anexar_csv(caminho, linha):
    novo = not caminho.exists()
    with open(caminho, "a", newline="", encoding="utf-8") as f:
        escritor = csv.writer(f)
        if novo:
            escritor.writerow(COLUNAS)
        escritor.writerow(linha)


def executar(cfg, registro, sock, pasta):
    pasta = Path(pasta)
    entregues = set()
    while True:
        try:
            dados, addr = sock.recvfrom(65535)
        except OSError as erro:
            registro.evento("erro_socket", detalhe=str(erro))
            continue
        remetente = cfg.nome_por_endereco(addr) or f"{addr[0]}:{addr[1]}"
        registro.evento("recebido", remetente=remetente, **campos_legiveis(dados))

        acao, pacote, detalhe = decidir(dados, remetente, cfg.recebe_de("C"), entregues)
        if pacote is None:
            registro.evento(acao, remetente=remetente, detalhe=detalhe, **campos_legiveis(dados))
            continue

        linha = [registro.id_execucao, datetime.now().isoformat(timespec="milliseconds"),
                 pacote["origem"], pacote["sequencia"], pacote["temperatura_c"],
                 pacote["ttl"], remetente]
        if acao == "entrega_unica":
            entregues.add((pacote["origem"], pacote["sequencia"]))
            _anexar_csv(pasta / "leituras.csv", linha)
        else:
            _anexar_csv(pasta / "duplicatas.csv", linha)
        registro.evento(acao, origem=pacote["origem"], sequencia=pacote["sequencia"],
                        remetente=remetente, ttl=pacote["ttl"],
                        detalhe=f"temperatura {pacote['temperatura_c']}")
