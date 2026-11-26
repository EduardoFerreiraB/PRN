import csv
import socket
import tempfile
import unittest
from pathlib import Path

from prn.config import carregar_config
from prn.pacote import montar, serializar
from testes.util import RAIZ, acoes, encerrar, esperar_evento, iniciar_no

CFG = carregar_config(RAIZ / "config.json")


class TestProcessos(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name) / "EXEC"
        self.pasta.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def test_porta_em_uso_sai_com_codigo_2(self):
        ocupante = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        ocupante.bind(CFG.endereco("R2"))
        self.addCleanup(ocupante.close)
        p = iniciar_no("R2", self.pasta)
        _, erro = p.communicate(timeout=5)
        self.assertEqual(p.returncode, 2)
        self.assertIn("em uso", erro.decode())

    def test_sigterm_registra_no_encerrado(self):
        p = iniciar_no("C", self.pasta)
        esperar_evento(self.pasta, "C", "no_iniciado")
        encerrar(p)
        self.assertEqual(p.returncode, 0)
        self.assertEqual(acoes(self.pasta, "C")[-1], "no_encerrado")

    def test_tres_saltos_manual(self):
        nos = [iniciar_no(n, self.pasta) for n in ("C", "R2", "R1")]
        self.addCleanup(encerrar, *nos)
        for n in ("C", "R2", "R1"):
            esperar_evento(self.pasta, n, "no_iniciado")
        falso_s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        falso_s.bind(CFG.endereco("S"))  # finge ser o sensor
        self.addCleanup(falso_s.close)

        falso_s.sendto(serializar(montar("S", "C", 1, 2, 26.5)), CFG.endereco("R1"))

        eventos = esperar_evento(self.pasta, "C", "entrega_unica")
        entrega = [e for e in eventos if e["acao"] == "entrega_unica"][0]
        self.assertEqual((entrega["ttl"], entrega["remetente"], entrega["sequencia"]), (0, "R2", 1))
        with open(self.pasta / "leituras.csv", encoding="utf-8") as f:
            linhas = list(csv.reader(f))
        self.assertEqual(len(linhas), 2)  # cabeçalho + 1 leitura
        self.assertEqual(linhas[1][-1], "R2")

    def test_remetente_invalido_e_lixo_nao_derrubam_o_no(self):
        p = iniciar_no("R1", self.pasta)
        self.addCleanup(encerrar, p)
        esperar_evento(self.pasta, "R1", "no_iniciado")
        intruso = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        intruso.bind(("127.0.0.1", 0))
        self.addCleanup(intruso.close)
        intruso.sendto(serializar(montar("S", "C", 1, 2, 26.5)), CFG.endereco("R1"))
        esperar_evento(self.pasta, "R1", "descarte_remetente")
        falso_s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        falso_s.bind(CFG.endereco("S"))
        self.addCleanup(falso_s.close)
        falso_s.sendto(b"\xff\x00lixo", CFG.endereco("R1"))
        esperar_evento(self.pasta, "R1", "descarte_formato")
        self.assertIsNone(p.poll())  # continua vivo


if __name__ == "__main__":
    unittest.main()
