import socket
import tempfile
import unittest
from pathlib import Path

from prn.config import Config
from prn.pacote import montar
from prn.rede import enviar
from prn.registro import Registro, ler_eventos, nova_execucao

CAMPOS_LOG = {"id_execucao", "horario", "no", "acao", "origem", "sequencia",
              "remetente", "proximo", "ttl", "detalhe"}


class TestRegistro(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_evento_grava_jsonl(self):
        idx, pasta = nova_execucao(self.tmp, "T2")
        r = Registro("R1", idx, pasta, cor=False)
        self.addCleanup(r.fechar)
        r.evento("recebido", origem="S", sequencia=1, remetente="S", ttl=2)
        ev = ler_eventos(pasta / "logs" / "R1.jsonl")
        self.assertEqual(len(ev), 1)
        self.assertEqual(ev[0]["acao"], "recebido")
        self.assertEqual(ev[0]["id_execucao"], idx)
        self.assertEqual(set(ev[0]), CAMPOS_LOG)
        self.assertIsNone(ev[0]["proximo"])
        self.assertTrue(idx.startswith("T2_"))

    def test_execucoes_no_mesmo_segundo_nao_colidem(self):
        a = nova_execucao(self.tmp, "T2")
        b = nova_execucao(self.tmp, "T2")
        self.assertNotEqual(a[0], b[0])
        self.assertNotEqual(a[1], b[1])

    def test_enviar_registra_tentativa_e_aceito(self):
        origem = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        destino = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        origem.bind(("127.0.0.1", 0))
        destino.bind(("127.0.0.1", 0))
        destino.settimeout(1)
        self.addCleanup(origem.close)
        self.addCleanup(destino.close)
        cfg = Config("127.0.0.1", {
            "A": {"porta": origem.getsockname()[1], "recebe_de": [], "envia_para": ["B"]},
            "B": {"porta": destino.getsockname()[1], "recebe_de": ["A"], "envia_para": []},
        })
        idx, pasta = nova_execucao(self.tmp, "X")
        r = Registro("A", idx, pasta, cor=False)
        self.addCleanup(r.fechar)

        ok = enviar(origem, r, cfg, montar("S", "C", 7, 2, 25.0), "B")

        self.assertTrue(ok)
        ev = ler_eventos(pasta / "logs" / "A.jsonl")
        self.assertEqual([e["acao"] for e in ev], ["envio_tentativa", "envio_aceito"])
        self.assertEqual((ev[1]["proximo"], ev[1]["sequencia"], ev[1]["ttl"]), ("B", 7, 2))
        dados, addr = destino.recvfrom(1024)
        self.assertEqual(addr, origem.getsockname())

    def test_enviar_registra_erro(self):
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.close()  # socket fechado força erro no sendto
        cfg = Config("127.0.0.1", {"B": {"porta": 50999, "recebe_de": [], "envia_para": []}})
        idx, pasta = nova_execucao(self.tmp, "X")
        r = Registro("A", idx, pasta, cor=False)
        self.addCleanup(r.fechar)
        self.assertFalse(enviar(sock, r, cfg, montar("S", "C", 1, 2, 25.0), "B"))
        acoes = [e["acao"] for e in ler_eventos(pasta / "logs" / "A.jsonl")]
        self.assertEqual(acoes, ["envio_tentativa", "envio_erro"])


if __name__ == "__main__":
    unittest.main()
