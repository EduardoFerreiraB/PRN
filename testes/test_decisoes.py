import unittest

from prn import coletor as col
from prn import retransmissor as rt
from prn.pacote import montar, serializar

P = serializar(montar("S", "C", 5, 2, 25.0))
P0 = serializar(montar("S", "C", 5, 0, 25.0))


class TestRetransmissor(unittest.TestCase):
    def test_remetente_nao_previsto(self):
        self.assertEqual(rt.decidir(P, "R3", ["S"], set())[0], "descarte_remetente")

    def test_remetente_desconhecido(self):
        self.assertEqual(rt.decidir(P, None, ["S"], set())[0], "descarte_remetente")

    def test_formato_invalido(self):
        acao, pacote, detalhe = rt.decidir(b"\xff", "S", ["S"], set())
        self.assertEqual(acao, "descarte_formato")
        self.assertIsNone(pacote)
        self.assertTrue(detalhe)

    def test_lixo_nao_json(self):
        self.assertEqual(rt.decidir(b"{oi", "S", ["S"], set())[0], "descarte_formato")

    def test_duplicata(self):
        self.assertEqual(rt.decidir(P, "S", ["S"], {("S", 5)})[0], "descarte_duplicata")

    def test_ttl_zero(self):
        self.assertEqual(rt.decidir(P0, "R1", ["R1"], set())[0], "descarte_ttl")

    def test_encaminhar_nao_altera_ttl_nem_conjunto(self):
        encaminhados = set()
        acao, pacote, _ = rt.decidir(P, "S", ["S"], encaminhados)
        self.assertEqual((acao, pacote["ttl"]), ("encaminhar", 2))
        self.assertEqual(encaminhados, set())


class TestColetor(unittest.TestCase):
    def test_entrega_com_ttl_zero(self):
        self.assertEqual(col.decidir(P0, "R2", ["R2", "R4"], set())[0], "entrega_unica")

    def test_duplicata(self):
        self.assertEqual(col.decidir(P0, "R4", ["R2", "R4"], {("S", 5)})[0], "duplicata")

    def test_remetente_nao_previsto(self):
        self.assertEqual(col.decidir(P0, "R1", ["R2", "R4"], set())[0], "descarte_remetente")

    def test_formato_invalido(self):
        self.assertEqual(col.decidir(b"[]", "R2", ["R2", "R4"], set())[0], "descarte_formato")


if __name__ == "__main__":
    unittest.main()
