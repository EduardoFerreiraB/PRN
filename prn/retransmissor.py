from prn.pacote import campos_legiveis, validar
from prn.rede import enviar


def decidir(dados, remetente, recebe_de, encaminhados):
    if remetente not in recebe_de:
        return "descarte_remetente", None, f"remetente {remetente} não permitido"
    pacote, motivo = validar(dados)
    if pacote is None:
        return "descarte_formato", None, motivo
    if (pacote["origem"], pacote["sequencia"]) in encaminhados:
        return "descarte_duplicata", pacote, "leitura já encaminhada"
    if pacote["ttl"] == 0:
        return "descarte_ttl", pacote, "ttl esgotado"
    return "encaminhar", pacote, None


def executar(cfg, no, registro, sock):
    proximo = cfg.envia_para(no)[0]
    encaminhados = set()  # identificadores (origem, sequencia) já enviados com sucesso
    while True:
        try:
            dados, addr = sock.recvfrom(65535)
        except OSError as erro:
            registro.evento("erro_socket", detalhe=str(erro))
            continue
        remetente = cfg.nome_por_endereco(addr) or f"{addr[0]}:{addr[1]}"
        registro.evento("recebido", remetente=remetente, **campos_legiveis(dados))

        acao, pacote, detalhe = decidir(dados, remetente, cfg.recebe_de(no), encaminhados)
        if acao != "encaminhar":
            campos = campos_legiveis(dados)
            registro.evento(acao, remetente=remetente, detalhe=detalhe, **campos)
            continue

        copia = dict(pacote, ttl=pacote["ttl"] - 1)
        if enviar(sock, registro, cfg, copia, proximo):
            # só marca como encaminhado depois que o socket aceitou o envio
            encaminhados.add((pacote["origem"], pacote["sequencia"]))
