import json
import tempfile
import unittest
from pathlib import Path

from analisar import atualizar_tabela, comparar, rastrear, resumir
from rodar_teste import executar_teste

RAPIDO = {"intervalo": 0.1, "espera_transito": 0.5, "espera_final": 0.5}


class TestIntegracao(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.raiz = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_todos_conferem_com_o_esperado(self):
        for t in ["T1", "T2", "T3", "T4", "T5", "T6", "T7"]:
            with self.subTest(t):
                p = executar_teste(t, raiz=self.raiz, **RAPIDO)
                c = comparar(resumir(p))
                self.assertTrue(c)
                self.assertTrue(all(ok for _, _, ok in c.values()), c)

    def test_resumo_t2(self):
        r = resumir(executar_teste("T2", raiz=self.raiz, **RAPIDO))
        self.assertEqual((r["teste"], r["geradas"], r["unicas"], r["duplicatas_c"]), ("T2", 10, 10, 10))
        self.assertEqual(r["envios_por_no"], {"S": 20, "R1": 10, "R2": 10, "R3": 10, "R4": 10})
        self.assertEqual((r["encaminhamentos"], r["envios_total"], r["taxa_entrega"]), (40, 60, 100.0))
        self.assertEqual(sum(r["envios_sem_recepcao"].values()), 0)

    def test_rastrear(self):
        p = executar_teste("T2", raiz=self.raiz, **RAPIDO)
        eventos = rastrear(p, 3)
        self.assertTrue(all(e["sequencia"] == 3 for e in eventos))
        pares = [(e["no"], e["acao"]) for e in eventos]
        self.assertIn(("S", "leitura_gerada"), pares)
        self.assertIn(("R1", "envio_aceito"), pares)
        self.assertIn(("R3", "envio_aceito"), pares)
        self.assertEqual(pares.count(("C", "entrega_unica")), 1)
        self.assertEqual(pares.count(("C", "duplicata")), 1)
        self.assertEqual([e["horario"] for e in eventos], sorted(e["horario"] for e in eventos))

    def test_tabela_markdown(self):
        p = executar_teste("T7", raiz=self.raiz, **RAPIDO)
        (p / "resumo.json").write_text(json.dumps(resumir(p)), encoding="utf-8")
        tabela = atualizar_tabela(self.raiz).read_text(encoding="utf-8")
        self.assertIn("| T7 |", tabela)
        self.assertIn("OK", tabela)


if __name__ == "__main__":
    unittest.main()
