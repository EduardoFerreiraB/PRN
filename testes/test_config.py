import unittest

from prn.config import carregar_config


class TestConfig(unittest.TestCase):
    def test_enderecos_e_vizinhos(self):
        c = carregar_config("config.json")
        self.assertEqual(c.endereco("R1"), ("127.0.0.1", 50002))
        self.assertEqual(c.nome_por_endereco(("127.0.0.1", 50006)), "C")
        self.assertIsNone(c.nome_por_endereco(("127.0.0.1", 9999)))
        self.assertEqual(c.envia_para("S"), ["R1", "R3"])
        self.assertEqual(c.recebe_de("C"), ["R2", "R4"])


if __name__ == "__main__":
    unittest.main()
