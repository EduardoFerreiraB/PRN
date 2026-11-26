import argparse
import sys
from pathlib import Path

from prn import coletor, retransmissor, sensor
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
    # opções usadas só pelo sensor S
    p.add_argument("--leituras", type=int, default=10, help="quantidade de leituras (0 = sem fim)")
    p.add_argument("--intervalo", type=float, default=2.0, help="segundos entre leituras")
    p.add_argument("--ttl-inicial", type=int, default=3)
    p.add_argument("--pausar-apos", type=int, default=0, help="pausa após esta leitura (0 = não pausa)")
    p.add_argument("--modo", choices=["normal", "t7"], default="normal")
    p.add_argument("--interativo", action="store_true", help="Enter pausa/retoma o sensor")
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
        sensor.executar(cfg, registro, sock, args.leituras, args.intervalo, args.ttl_inicial,
                        args.pausar_apos, args.modo, args.interativo)
        registro.evento("no_encerrado", detalhe="fim das leituras")
    else:
        retransmissor.executar(cfg, args.papel, registro, sock)


if __name__ == "__main__":
    main()
