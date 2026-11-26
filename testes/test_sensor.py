import csv
import subprocess
import tempfile
import time
import unittest
from pathlib import Path

from prn.registro import ler_eventos
from testes.util import acoes, encerrar, esperar_evento, iniciar_no

RECEPTORES = ("C", "R2", "R4", "R1", "R3")


class TestSensor(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.pasta = Path(self._tmp.name) / "EXEC"
        self.pasta.mkdir()

    def tearDown(self):
        self._tmp.cleanup()

    def subir(self, nos):
        procs = [iniciar_no(n, self.pasta) for n in nos]
        self.addCleanup(encerrar, *procs)
        for n in nos:
            esperar_evento(self.pasta, n, "no_iniciado")

    def test_sensor_dois_caminhos(self):
        self.subir(RECEPTORES)
        s = iniciar_no("S", self.pasta, "--leituras", "3", "--intervalo", "0.1")
        self.addCleanup(encerrar, s)
        self.assertEqual(s.wait(timeout=10), 0)
        esperar_evento(self.pasta, "C", "duplicata", 3)

        ev = ler_eventos(self.pasta / "logs" / "S.jsonl")
        geradas = [e for e in ev if e["acao"] == "leitura_gerada"]
        aceitos = [e for e in ev if e["acao"] == "envio_aceito"]
        self.assertEqual([g["sequencia"] for g in geradas], [1, 2, 3])
        self.assertTrue(all(g["ttl"] == 3 for g in geradas))
        self.assertEqual(sorted(e["proximo"] for e in aceitos), ["R1"] * 3 + ["R3"] * 3)
        self.assertTrue(all(e["ttl"] == 2 for e in aceitos))

        temperaturas = {g["sequencia"]: g["detalhe"] for g in geradas}
        for arquivo in ("leituras.csv", "duplicatas.csv"):
            with open(self.pasta / arquivo, encoding="utf-8") as f:
                for linha in csv.DictReader(f):
                    self.assertEqual(linha["temperatura_c"], temperaturas[int(linha["sequencia"])])
        self.assertEqual(acoes(self.pasta, "C").count("entrega_unica"), 3)

    def test_sensor_pausa_e_retoma_por_stdin(self):
        self.subir(RECEPTORES)
        s = iniciar_no("S", self.pasta, "--leituras", "4", "--pausar-apos", "2",
                       "--intervalo", "0.1", stdin=subprocess.PIPE)
        self.addCleanup(encerrar, s)
        esperar_evento(self.pasta, "S", "sensor_pausado")
        time.sleep(0.4)
        self.assertEqual(acoes(self.pasta, "S").count("leitura_gerada"), 2)
        s.stdin.write(b"\n")
        s.stdin.flush()
        self.assertEqual(s.wait(timeout=10), 0)
        a = acoes(self.pasta, "S")
        self.assertEqual(a.count("leitura_gerada"), 4)
        self.assertIn("sensor_retomado", a)

    def test_interativo_enter_pausa_leituras_sem_fim(self):
        self.subir(RECEPTORES)
        s = iniciar_no("S", self.pasta, "--leituras", "0", "--interativo",
                       "--intervalo", "0.05", stdin=subprocess.PIPE)
        self.addCleanup(encerrar, s)
        esperar_evento(self.pasta, "S", "leitura_gerada", 3)
        s.stdin.write(b"\n")
        s.stdin.flush()
        esperar_evento(self.pasta, "S", "sensor_pausado")
        time.sleep(0.2)
        antes = acoes(self.pasta, "S").count("leitura_gerada")
        time.sleep(0.4)
        self.assertEqual(acoes(self.pasta, "S").count("leitura_gerada"), antes)
        self.assertIsNone(s.poll())

    def test_modo_t7_envia_duas_copias_a_r1(self):
        self.subir(("C", "R2", "R1"))
        s = iniciar_no("S", self.pasta, "--modo", "t7", "--intervalo", "0.1")
        self.addCleanup(encerrar, s)
        self.assertEqual(s.wait(timeout=10), 0)
        esperar_evento(self.pasta, "R1", "descarte_duplicata")
        esperar_evento(self.pasta, "C", "entrega_unica")
        ev = ler_eventos(self.pasta / "logs" / "S.jsonl")
        aceitos = [e for e in ev if e["acao"] == "envio_aceito"]
        self.assertEqual([(e["proximo"], e["sequencia"], e["ttl"]) for e in aceitos],
                         [("R1", 1, 2), ("R1", 1, 2)])
        self.assertEqual(acoes(self.pasta, "R1").count("envio_aceito"), 1)


if __name__ == "__main__":
    unittest.main()
