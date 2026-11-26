import random
import sys
import threading
import time

from prn.pacote import montar
from prn.rede import enviar


class Pausa:

    def __init__(self, registro):
        self.registro = registro
        self.rodando = threading.Event()
        self.rodando.set()

    def pausar(self, motivo):
        self.rodando.clear()
        self.registro.evento("sensor_pausado", detalhe=motivo)

    def retomar(self):
        self.rodando.set()
        self.registro.evento("sensor_retomado")

    def ouvir_teclado(self):
        for _ in sys.stdin:  # cada Enter
            if self.rodando.is_set():
                self.pausar("Enter pressionado")
            else:
                self.retomar()

    def esperar_liberacao(self):
        self.rodando.wait()


def gerar_temperatura():
    return round(random.uniform(20.0, 35.0), 1)


def executar(cfg, registro, sock, leituras, intervalo, ttl_inicial, pausar_apos, modo, interativo):
    pausa = Pausa(registro)
    if interativo or pausar_apos > 0:
        threading.Thread(target=pausa.ouvir_teclado, daemon=True).start()

    if modo == "t7":
        # T7: uma única leitura enviada duas vezes, idêntica, somente para R1
        temperatura = gerar_temperatura()
        registro.evento("leitura_gerada", origem="S", sequencia=1, ttl=ttl_inicial,
                        detalhe=str(temperatura))
        pacote = montar("S", "C", 1, ttl_inicial - 1, temperatura)
        enviar(sock, registro, cfg, pacote, "R1")
        enviar(sock, registro, cfg, pacote, "R1")
        return

    sequencia = 0
    while leituras == 0 or sequencia < leituras:
        pausa.esperar_liberacao()
        sequencia += 1
        temperatura = gerar_temperatura()
        registro.evento("leitura_gerada", origem="S", sequencia=sequencia, ttl=ttl_inicial,
                        detalhe=str(temperatura))
        # a mesma leitura vai para os dois caminhos, cada cópia já com TTL - 1
        pacote = montar("S", "C", sequencia, ttl_inicial - 1, temperatura)
        for vizinho in cfg.envia_para("S"):
            enviar(sock, registro, cfg, pacote, vizinho)

        if sequencia == leituras:
            break
        if sequencia == pausar_apos:
            pausa.pausar(f"pausa programada após a leitura {sequencia}")
            pausa.esperar_liberacao()
        time.sleep(intervalo)
