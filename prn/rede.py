import signal
import socket
import sys

from prn.pacote import serializar


def abrir_socket(cfg, no):
    """Cria o socket UDP na porta fixa do nó (usada para enviar e receber).
    Se a porta estiver em uso, o OSError sobe para quem chamou."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.bind(cfg.endereco(no))
    return sock


def enviar(sock, registro, cfg, pacote, proximo):
    campos = {"origem": pacote["origem"], "sequencia": pacote["sequencia"],
              "proximo": proximo, "ttl": pacote["ttl"]}
    registro.evento("envio_tentativa", **campos)
    try:
        sock.sendto(serializar(pacote), cfg.endereco(proximo))
    except OSError as erro:
        registro.evento("envio_erro", detalhe=str(erro), **campos)
        return False
    registro.evento("envio_aceito", **campos)
    return True


def instalar_encerramento(registro):
    def encerrar(sinal, quadro):
        registro.evento("no_encerrado", detalhe=signal.Signals(sinal).name)
        sys.exit(0)
    signal.signal(signal.SIGINT, encerrar)
    signal.signal(signal.SIGTERM, encerrar)
