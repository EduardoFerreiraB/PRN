import json
import socket
import tempfile
import threading
import time
import unittest
from pathlib import Path

import analisar
from prn.config import carregar_config
from prn.pacote import campos_legiveis, validar
from prn.registro import Registro, nova_execucao
from rodar_teste import executar_teste
from testes.util import RAIZ, encerrar, esperar_evento, iniciar_no

CFG = carregar_config(RAIZ / "config.json")
ANINHADO = b"[" * 60000


class TestRevisao(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)

    def tearDown(self):
        self._tmp.cleanup()

    def test_json_profundamente_aninhado_e_rejeitado(self):
        pacote, motivo = validar(ANINHADO)
        self.assertIsNone(pacote)
        self.assertTrue(motivo)
        self.assertEqual(campos_legiveis(ANINHADO), {})

    def test_json_aninhado_nao_derruba_o_no(self):
        pasta = self.tmp / "EXEC"
        pasta.mkdir()
        p = iniciar_no("R1", pasta)
        self.addCleanup(encerrar, p)
        esperar_evento(pasta, "R1", "no_iniciado")
        falso_s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        falso_s.bind(CFG.endereco("S"))
        self.addCleanup(falso_s.close)
        falso_s.sendto(ANINHADO, CFG.endereco("R1"))
        esperar_evento(pasta, "R1", "descarte_formato")
        self.assertIsNone(p.poll())

    def test_registro_reentrante_para_o_tratador_de_sinal(self):
        # o tratador de Ctrl+C chama evento() podendo interromper outro evento() em andamento
        idx, pasta = nova_execucao(self.tmp, "X")
        r = Registro("R1", idx, pasta, cor=False)
        self.addCleanup(r.fechar)

        def reentrar():
            with r._trava:
                r.evento("no_encerrado")
        t = threading.Thread(target=reentrar, daemon=True)
        t.start()
        t.join(1)
        self.assertFalse(t.is_alive(), "evento() travou com a trava já adquirida")

    def test_resumo_registra_intervalo_e_tabela_mostra(self):
        p = executar_teste("T7", raiz=self.tmp, intervalo=0.1, espera_transito=0.5, espera_final=0.5)
        r = analisar.processar(p)
        self.assertEqual(r["intervalo"], 0.1)
        tabela = (self.tmp / "tabela_resultados.md").read_text(encoding="utf-8")
        self.assertIn("Intervalo", tabela)
        self.assertIn("| 0.1 s |", tabela)

    def test_tabela_usa_execucao_mais_recente_mesmo_no_mesmo_segundo(self):
        base = {"teste": "T2", "geradas": 10, "unicas": 10, "duplicatas_c": 10,
                "envios_por_no": {n: 0 for n in analisar.EMISSORES}, "envios_total": 60,
                "encaminhamentos": 40, "envios_sem_recepcao": {}, "descartes": {},
                "descartes_por_no": {}, "taxa_entrega": 100.0, "intervalo": 2.0}
        antiga, nova = self.tmp / "T2_20261126-143005", self.tmp / "T2_20261126-143005-2"
        for pasta, inicio in ((antiga, "2026-11-26T14:30:05.100"), (nova, "2026-11-26T14:30:05.900")):
            pasta.mkdir()
            dados = dict(base, id_execucao=pasta.name, inicio=inicio)
            (pasta / "resumo.json").write_text(json.dumps(dados), encoding="utf-8")
        tabela = analisar.atualizar_tabela(self.tmp).read_text(encoding="utf-8")
        self.assertIn("T2_20261126-143005-2", tabela)
        self.assertNotIn("| T2_20261126-143005 |", tabela)


if __name__ == "__main__":
    unittest.main()
