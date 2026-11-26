import socket
import tempfile
import unittest
from pathlib import Path

from prn.config import carregar_config
from prn.registro import ler_eventos
from rodar_teste import TESTES, executar_teste
from testes.util import RAIZ

CFG = carregar_config(RAIZ / "config.json")


class TestOrquestrador(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_tabela_de_testes(self):
        self.assertEqual(sorted(TESTES), ["T1", "T2", "T3", "T4", "T5", "T6", "T7"])
        self.assertEqual(TESTES["T5"]["desligar"], ["R2", "R4"])
        self.assertEqual(TESTES["T1"]["nos"], ["S", "R1", "R2", "C"])

    def test_t4_rapido(self):
        p = executar_teste("T4", intervalo=0.1, raiz=self.raiz, espera_transito=0.5, espera_final=0.5)
        self.assertTrue(p.name.startswith("T4_"))
        orq = [e["acao"] for e in ler_eventos(p / "logs" / "orquestrador.jsonl")]
        self.assertEqual(orq.count("no_desligado"), 1)
        self.assertIn("interrupcao_confirmada", orq)
        self.assertEqual(orq[-1], "teste_concluido")
        self.assertEqual(ler_eventos(p / "logs" / "R2.jsonl")[-1]["acao"], "no_encerrado")
        s = [e["acao"] for e in ler_eventos(p / "logs" / "S.jsonl")]
        self.assertEqual(s.count("leitura_gerada"), 20)
        # a retomada do sensor acontece só depois da interrupção confirmada
        self.assertLess(s.index("sensor_pausado"), s.index("sensor_retomado"))
        # nenhum processo sobrando: todas as portas podem ser abertas de novo
        for no in CFG.nos:
            sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
            sock.bind(CFG.endereco(no))
            sock.close()


if __name__ == "__main__":
    unittest.main()
