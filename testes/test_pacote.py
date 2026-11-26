import json
import unittest

from prn.pacote import montar, serializar, validar

BOM = {"origem": "S", "destino": "C", "sequencia": 42, "ttl": 2, "temperatura_c": 27.4}


def com(**mudancas):
    """Devolve o pacote BOM serializado com alguns campos alterados."""
    p = dict(BOM)
    p.update(mudancas)
    return json.dumps(p, allow_nan=True).encode()


class TestPacote(unittest.TestCase):
    def test_valido(self):
        self.assertEqual(validar(serializar(BOM)), (BOM, None))

    def test_montar(self):
        self.assertEqual(montar("S", "C", 42, 2, 27.4), BOM)

    def test_ttl_zero_valido(self):
        pacote, motivo = validar(com(ttl=0))
        self.assertIsNone(motivo)
        self.assertEqual(pacote["ttl"], 0)

    def test_temperatura_inteira_valida(self):
        self.assertIsNone(validar(com(temperatura_c=27))[1])

    def test_rejeicoes(self):
        sem_ttl = dict(BOM)
        del sem_ttl["ttl"]
        casos = {
            "nao utf8": b"\xff\xfe",
            "nao json": b"nao json",
            "lista": b"[1,2]",
            "campo faltando": json.dumps(sem_ttl).encode(),
            "campo extra": com(x=1),
            "destino errado": com(destino="R2"),
            "sequencia texto": com(sequencia="42"),
            "sequencia zero": com(sequencia=0),
            "sequencia bool": com(sequencia=True),
            "ttl negativo": com(ttl=-1),
            "ttl float": com(ttl=2.0),
            "ttl bool": com(ttl=True),
            "temperatura texto": com(temperatura_c="27"),
            "temperatura nan": com(temperatura_c=float("nan")),
            "temperatura inf": com(temperatura_c=float("inf")),
            "temperatura bool": com(temperatura_c=False),
            "origem numero": com(origem=5),
        }
        for nome, dados in casos.items():
            with self.subTest(nome):
                pacote, motivo = validar(dados)
                self.assertIsNone(pacote)
                self.assertIsInstance(motivo, str)
                self.assertTrue(motivo)


if __name__ == "__main__":
    unittest.main()
