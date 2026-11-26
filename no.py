import argparse
import sys
from pathlib import Path

from prn import coletor, retransmissor
from prn.config import carregar_config
from prn.rede import abrir_socket, instalar_encerramento
from prn.registro import Registro


def ler_argumentos():
    p = argparse.ArgumentParser(description="Nó da rede PRN")
    p.add_argument("--papel", required=True, choices=["S", "R1", "R2", "R3", "R4", "C"])
    p.add_argument("--execucao", required=True, help="identificador da execução")
    p.add_argument("--saida", required=True, help="pasta da execução (logs e CSVs)")
    p.add_argument("--config", default="config.json")
    p.add_argument("--sem-cor", action="store_true", help="terminal sem cores")
    return p.parse_args()


def main():
    args = ler_argumentos()
    cfg = carregar_config(args.config)
    porta = cfg.endereco(args.papel)[1]
    try:
        sock = abrir_socket(cfg, args.papel)
    except OSError:
        print(f"erro: porta {porta} em uso (outro nó já está rodando?)", file=sys.stderr)
        sys.exit(2)

    registro = Registro(args.papel, args.execucao, Path(args.saida), cor=not args.sem_cor)
    instalar_encerramento(registro)
    registro.evento("no_iniciado", detalhe=f"porta {porta}")

    if args.papel == "C":
        coletor.executar(cfg, registro, sock, Path(args.saida))
    elif args.papel == "S":
        raise NotImplementedError("sensor ainda não implementado")
    else:
        retransmissor.executar(cfg, args.papel, registro, sock)


if __name__ == "__main__":
    main()
