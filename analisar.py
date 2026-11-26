import argparse
import json
from collections import Counter
from pathlib import Path

from prn.registro import ler_eventos

RAIZ = Path(__file__).resolve().parent
EMISSORES = ["S", "R1", "R2", "R3", "R4"]
RETRANSMISSORES = ["R1", "R2", "R3", "R4"]

ESPERADO = {
    "T1": {"geradas": 10, "unicas": 10, "duplicatas_c": 0, "envios_total": 40,
           "envios_por_no.S": 20, "envios_por_no.R1": 10, "envios_por_no.R2": 10,
           "envios_sem_recepcao.S": 10},
    "T2": {"geradas": 10, "unicas": 10, "duplicatas_c": 10, "encaminhamentos": 40,
           "envios_total": 60},
    "T3": {"geradas": 20, "unicas": 20, "duplicatas_c": 10, "envios_sem_recepcao.S": 10},
    "T4": {"geradas": 20, "unicas": 20, "duplicatas_c": 10, "envios_sem_recepcao.R1": 10},
    "T5": {"geradas": 20, "unicas": 10, "duplicatas_c": 10, "taxa_entrega": 50.0,
           "envios_sem_recepcao.R1": 10, "envios_sem_recepcao.R3": 10},
    "T6": {"geradas": 10, "unicas": 0, "duplicatas_c": 0,
           "descartes_por_no.R2.descarte_ttl": 10, "descartes_por_no.R4.descarte_ttl": 10},
    "T7": {"geradas": 1, "unicas": 1, "envios_por_no.S": 2, "encaminhamentos": 2,
           "descartes_por_no.R1.descarte_duplicata": 1},
}


def _eventos_por_no(pasta):
    return {arq.stem: ler_eventos(arq) for arq in sorted((Path(pasta) / "logs").glob("*.jsonl"))}


def resumir(pasta):
    pasta = Path(pasta)
    por_no = _eventos_por_no(pasta)

    def contar(no, acao):
        return sum(e["acao"] == acao for e in por_no.get(no, []))

    envios = {no: contar(no, "envio_aceito") for no in EMISSORES}

    sem_recepcao = {}
    for no in EMISSORES:
        enviados = Counter((e["proximo"], e["sequencia"]) for e in por_no.get(no, [])
                           if e["acao"] == "envio_aceito")
        faltando = 0
        for (destino, seq), qtd in enviados.items():
            recebidos = sum(1 for e in por_no.get(destino, [])
                            if e["acao"] == "recebido" and e["remetente"] == no and e["sequencia"] == seq)
            faltando += max(0, qtd - recebidos)
        sem_recepcao[no] = faltando

    descartes_por_no = {}
    for no, eventos in por_no.items():
        if no == "orquestrador":
            continue
        c = Counter(e["acao"] for e in eventos if e["acao"].startswith("descarte_"))
        if c:
            descartes_por_no[no] = dict(c)
    descartes = Counter()
    for c in descartes_por_no.values():
        descartes.update(c)

    info = pasta / "execucao.json"  # gravado pelo rodar_teste.py (ausente na demo)
    execucao = json.loads(info.read_text(encoding="utf-8")) if info.exists() else {}

    geradas = contar("S", "leitura_gerada")
    unicas = contar("C", "entrega_unica")
    return {
        "teste": pasta.name.split("_")[0],
        "id_execucao": pasta.name,
        "intervalo": execucao.get("intervalo"),
        "inicio": execucao.get("inicio"),
        "geradas": geradas,
        "unicas": unicas,
        "duplicatas_c": contar("C", "duplicata"),
        "envios_por_no": envios,
        "envios_total": sum(envios.values()),
        "encaminhamentos": sum(envios[n] for n in RETRANSMISSORES),
        "envios_sem_recepcao": sem_recepcao,
        "descartes": dict(descartes),
        "descartes_por_no": descartes_por_no,
        "taxa_entrega": round(100 * unicas / geradas, 1) if geradas else 0.0,
    }


def _valor(resumo, chave):
    atual = resumo
    for parte in chave.split("."):
        if not isinstance(atual, dict):
            return 0
        atual = atual.get(parte, 0)
    return atual


def comparar(resumo):
    resultado = {}
    for chave, esperado in ESPERADO.get(resumo["teste"], {}).items():
        obtido = _valor(resumo, chave)
        resultado[chave] = (esperado, obtido, obtido == esperado)
    return resultado


def rastrear(pasta, seq):
    eventos = [e for lista in _eventos_por_no(pasta).values() for e in lista
               if e.get("sequencia") == seq]
    return sorted(eventos, key=lambda e: e["horario"])


def atualizar_tabela(raiz=RAIZ / "resultados"):
    raiz = Path(raiz)
    resumos = [json.loads(arq.read_text(encoding="utf-8")) for arq in raiz.glob("*/resumo.json")]
    resumos.sort(key=lambda r: (r.get("inicio") or "", r["id_execucao"]))  # ordem cronológica
    mais_recente = {}
    for r in resumos:
        if r["teste"] in ESPERADO:
            mais_recente[r["teste"]] = r
    linhas = [
        "# Tabela de resultados",
        "",
        "| Teste | Execução | Intervalo | Geradas | Únicas em C | Duplicatas em C | Envios S/R1/R2/R3/R4 "
        "| Envios total | Envios sem recepção | Descartes | Taxa de entrega | Conferência |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for teste in sorted(mais_recente):
        r = mais_recente[teste]
        envios = "/".join(str(r["envios_por_no"][n]) for n in EMISSORES)
        sem = ", ".join(f"{n}={q}" for n, q in r["envios_sem_recepcao"].items() if q) or "0"
        desc = ", ".join(f"{no}: {m.removeprefix('descarte_')}={q}"
                         for no, c in sorted(r["descartes_por_no"].items()) for m, q in c.items()) or "—"
        ok = all(c for _, _, c in comparar(r).values())
        intervalo = f"{r['intervalo']} s" if r.get("intervalo") is not None else "?"
        linhas.append(f"| {teste} | {r['id_execucao']} | {intervalo} | {r['geradas']} | {r['unicas']} | "
                      f"{r['duplicatas_c']} | {envios} | {r['envios_total']} | {sem} | {desc} | "
                      f"{r['taxa_entrega']}% | {'OK' if ok else 'DIVERGE'} |")
    destino = raiz / "tabela_resultados.md"
    destino.write_text("\n".join(linhas) + "\n", encoding="utf-8")
    return destino


def processar(pasta):
    pasta = Path(pasta)
    r = resumir(pasta)
    (pasta / "resumo.json").write_text(json.dumps(r, indent=2, ensure_ascii=False), encoding="utf-8")
    atualizar_tabela(pasta.parent)
    print(f"{r['id_execucao']}: geradas={r['geradas']} únicas={r['unicas']} "
          f"duplicatas={r['duplicatas_c']} envios={r['envios_total']} taxa={r['taxa_entrega']}%")
    for chave, (esperado, obtido, ok) in comparar(r).items():
        print(f"   {'OK     ' if ok else 'DIVERGE'} {chave}: esperado {esperado}, obtido {obtido}")
    return r


def main():
    p = argparse.ArgumentParser(description="Análise dos logs da PRN")
    sub = p.add_subparsers(dest="comando", required=True)
    sub.add_parser("resumo").add_argument("pasta")
    r = sub.add_parser("rastrear")
    r.add_argument("pasta")
    r.add_argument("--seq", type=int, required=True)
    sub.add_parser("tabela")
    args = p.parse_args()

    if args.comando == "resumo":
        processar(args.pasta)
    elif args.comando == "rastrear":
        for e in rastrear(args.pasta, args.seq):
            rota = f"{e['remetente'] or ''}→{e['proximo'] or ''}".strip("→")
            print(f"{e['horario'][11:]}  {e['no']:<3} {e['acao']:<18} {rota:<8} "
                  f"ttl={e['ttl']}  {e['detalhe'] or ''}")
    else:
        print(atualizar_tabela())


if __name__ == "__main__":
    main()
