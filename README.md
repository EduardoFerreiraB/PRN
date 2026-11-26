# Rede por pacotes (PRN) com quatro retransmissores

Trabalho da disciplina de Redes Móveis, do curso de Engenharia de Software do IFG Campus Inhumas, 2026/2.

## Integrantes

- Eduardo Ferreira de Brito Matos
- Thiago Ferreira
- Pedro Americo

## Objetivo

Levar leituras fictícias de temperatura de um sensor **S** até um coletor **C**
por dois caminhos de três saltos. Cada caminho passa por dois retransmissores.
O sistema controla duplicatas, limita os saltos com TTL, valida os pacotes e
mostra o efeito de falhas. São seis processos Python no mesmo computador, cada
um com uma porta UDP fixa.

## Topologia

```
              ┌──→ R1 ──→ R2 ──┐
  S (sensor) ─┤                ├──→ C (coletor)
              └──→ R3 ──→ R4 ──┘
```

| Nó | Porta UDP | Recebe de | Envia para | Responsabilidade |
|---|---|---|---|---|
| S  | 50001 | —       | R1, R3 | Gerar a leitura e enviar uma cópia por caminho |
| R1 | 50002 | S       | R2     | Encaminhar a primeira cópia válida |
| R2 | 50003 | R1      | C      | Entregar a cópia do caminho superior |
| R3 | 50004 | S       | R4     | Encaminhar a primeira cópia válida |
| R4 | 50005 | R3      | C      | Entregar a cópia do caminho inferior |
| C  | 50006 | R2, R4  | —      | Salvar cada leitura uma vez e registrar duplicatas |

Os vizinhos e as portas estão definidos em [`config.json`](config.json). Cada
nó usa a mesma porta para enviar e receber. O remetente de cada salto é
identificado pelo endereço e pela porta de origem do datagrama.

## Pacote

```json
{"origem": "S", "destino": "C", "sequencia": 42, "ttl": 2, "temperatura_c": 27.4}
```

| Campo | Regra de validação |
|---|---|
| `origem` | texto |
| `destino` | texto, igual a `"C"` |
| `sequencia` | inteiro ≥ 1; começa em 1 e aumenta a cada leitura |
| `ttl` | inteiro ≥ 0. Vale 3 na geração e 2 na cópia enviada por S |
| `temperatura_c` | número finito (o sensor gera valores entre 20,0 e 35,0, com uma casa decimal) |

O pacote precisa ter exatamente esses cinco campos. `true`/`false` não contam
como número. O par `(origem, sequencia)` identifica a leitura.

### O que cada nó faz ao receber um datagrama

1. **Retransmissor** (R1 a R4):
   - registra `recebido`;
   - verifica, nesta ordem: remetente permitido → formato, campos e destino → leitura já encaminhada → TTL zero;
   - se passou em tudo, envia uma cópia com TTL − 1 ao próximo nó;
   - só marca a leitura como encaminhada **depois que o socket aceita o envio**.
2. **Coletor**: valida o remetente (R2 ou R4) e o formato, e aceita TTL 0.
   - A primeira cópia de cada leitura vai para `leituras.csv`.
   - As cópias seguintes vão para `duplicatas.csv`.

## Ambiente

| Item | Versão |
|---|---|
| Sistema | Ubuntu 26.04 LTS (também funciona no WSL 2) |
| Python | 3.14.4, somente com a biblioteca padrão (nada a instalar via pip) |
| tmux | qualquer versão ≥ 3.1, necessário apenas para `./demo.sh` |

Detalhes em [`ambiente.txt`](ambiente.txt).

## Como reproduzir

Todos os comandos devem ser rodados na raiz do repositório.

```bash
git clone <url-do-repositório>
cd <pasta-do-repositório>

# 1. Testes automatizados (unitários e T1–T7 em versão acelerada), cerca de 30 s
python3 -m unittest discover -s testes -v

# 2. Testes obrigatórios oficiais (intervalo de 2 s), cerca de 4 min no total
python3 rodar_teste.py todos

# ou um teste por vez
python3 rodar_teste.py T3
```

Cada execução cria `resultados/<TESTE>_<AAAAMMDD-HHMMSS>/`. Ao final, o
analisador imprime a conferência com os números esperados e atualiza
[`resultados/tabela_resultados.md`](resultados/tabela_resultados.md).

### O que cada teste faz

| Teste | Configuração | Evidência esperada |
|---|---|---|
| T1 | S, R1, R2, C; 10 leituras | 10 entregas pelos três saltos do caminho superior |
| T2 | os seis nós; 10 leituras | 10 únicas, 10 duplicatas, 40 encaminhamentos, 60 envios |
| T3 | 20 leituras; R1 é desligado na pausa após a leitura 10 | as leituras 11 a 20 chegam pelo caminho R3 → R4 |
| T4 | 20 leituras; R2 é desligado na pausa | R1 continua enviando a R2 (sem recepção); R3 → R4 mantém as entregas |
| T5 | 20 leituras; R2 e R4 são desligados na pausa | as leituras 11 a 20 não chegam a C (taxa de 50%) |
| T6 | os seis nós com TTL inicial 2 | R2 e R4 recebem TTL 0 e descartam |
| T7 | S, R1, R2, C; S envia duas cópias idênticas a R1 | R1 encaminha uma e descarta a outra; C recebe 1 leitura |

Nos testes T3 a T5, o sensor pausa depois da leitura 10. O orquestrador então:
1. espera 3 s para os pacotes em trânsito chegarem;
2. desliga os nós indicados com SIGTERM;
3. confirma que os processos terminaram (`interrupcao_confirmada`);
4. retoma o sensor a partir da leitura 11.

No fim de qualquer teste, ele espera 5 s antes de encerrar os receptores.

### Analisar e rastrear uma leitura

```bash
# números do teste e conferência com o esperado
python3 analisar.py resumo resultados/T2_<data-hora>

# percurso completo da leitura 5 em todos os nós
python3 analisar.py rastrear resultados/T2_<data-hora> --seq 5

# reescreve a tabela de resultados
python3 analisar.py tabela
```

## Demonstração ao vivo (tmux)

```bash
sudo apt install tmux      # só na primeira vez
./demo.sh                  # leituras sem fim, TTL 3, intervalo de 2 s
./demo.sh --ttl 2          # mostra o descarte por TTL
./demo.sh --leituras 20 --pausar-apos 10
```

A demo abre seis painéis, um por nó:

```
┌─ S (sensor) ─┬──── R1 ──────┬──── R2 ──────┐
├─ C (coletor)─┼──── R3 ──────┼──── R4 ──────┤
```

- **Ctrl+C** num painel derruba aquele nó, o que simula uma falha.
- **Enter** no painel S pausa ou retoma o sensor.
- Dá para escolher o painel com o mouse.
- `tmux kill-session -t prn` encerra tudo.
- Os logs ficam em `resultados/demo_<data-hora>/`, então o `analisar.py rastrear` também funciona.

### Plano B: seis terminais à mão

Se o tmux não estiver disponível, abra seis terminais na raiz do repositório
e rode um comando em cada, **nesta ordem** (receptores antes do sensor):

```bash
python3 no.py --papel C  --execucao demo_manual --saida resultados/demo_manual
python3 no.py --papel R2 --execucao demo_manual --saida resultados/demo_manual
python3 no.py --papel R4 --execucao demo_manual --saida resultados/demo_manual
python3 no.py --papel R1 --execucao demo_manual --saida resultados/demo_manual
python3 no.py --papel R3 --execucao demo_manual --saida resultados/demo_manual
python3 no.py --papel S  --execucao demo_manual --saida resultados/demo_manual --leituras 0 --interativo
```

Opções do sensor:

| Opção | Efeito |
|---|---|
| `--leituras N` | 0 = sem fim |
| `--intervalo X` | segundos entre leituras |
| `--ttl-inicial N` | TTL da leitura gerada |
| `--pausar-apos K` | pausa depois da leitura K |
| `--modo t7` | envia duas cópias idênticas a R1 |
| `--interativo` | Enter pausa e retoma o sensor |

## Estrutura

```
config.json          portas e vizinhos
no.py                programa único: --papel S|R1|R2|R3|R4|C
prn/pacote.py        formato e validação do pacote
prn/registro.py      logs JSONL e saída colorida no terminal
prn/rede.py          socket UDP, envio registrado, encerramento limpo
prn/sensor.py        papel S
prn/retransmissor.py papéis R1..R4
prn/coletor.py       papel C
rodar_teste.py       orquestra T1..T7
analisar.py          resumo, conferência, tabela e rastreio
demo.sh              demonstração ao vivo em tmux
testes/              testes automatizados (unittest)
resultados/          uma pasta por execução e a tabela de resultados
```

Conteúdo de cada pasta em `resultados/<execução>/`:

| Arquivo | Conteúdo |
|---|---|
| `logs/<NÓ>.jsonl` | um evento por linha |
| `logs/orquestrador.jsonl` | desligamentos e confirmação da interrupção |
| `leituras.csv` | leituras únicas salvas por C |
| `duplicatas.csv` | duplicatas recebidas por C |
| `resumo.json` | números consolidados da execução |
| `console/<NÓ>.txt` | saída de terminal de cada nó |

## Logs

Campos de cada evento: `id_execucao, horario, no, acao, origem, sequencia,
remetente, proximo, ttl, detalhe`.

| Ação | Significado |
|---|---|
| `no_iniciado` / `no_encerrado` | o nó abriu a porta / foi encerrado (Ctrl+C, SIGTERM ou fim das leituras) |
| `leitura_gerada` | S criou uma leitura (TTL 3; a temperatura vai em `detalhe`) |
| `envio_tentativa` | o nó vai chamar `sendto` |
| `envio_aceito` | o socket aceitou o datagrama. **Não prova a chegada** |
| `envio_erro` | o `sendto` falhou |
| `recebido` | o datagrama chegou ao nó. **É isso que confirma a recepção** |
| `entrega_unica` | C salvou a leitura (primeira cópia) |
| `duplicata` | C recebeu de novo uma leitura já salva |
| `descarte_duplicata` | um retransmissor recebeu uma leitura que já tinha encaminhado |
| `descarte_ttl` | chegou com TTL 0 a um retransmissor (limite de saltos) |
| `descarte_formato` | JSON, campos, tipos ou destino inválidos |
| `descarte_remetente` | veio de um nó que não é vizinho previsto |
| `erro_socket` | erro na recepção; o nó continua funcionando |
| `sensor_pausado` / `sensor_retomado` | pausa do sensor |

O analisador mostra os **envios sem recepção**: envios que o socket aceitou,
mas sem nenhum `recebido` correspondente no log do destino. É assim que
aparece um envio a um nó desligado.

## Resultados

Veja [`resultados/tabela_resultados.md`](resultados/tabela_resultados.md).

## Limitações da emulação

- Todos os nós rodam no mesmo computador, via `127.0.0.1`. Alcance, interferência,
  perda e atraso de rádio não são simulados; a conectividade é só a lista de
  vizinhos.
- `envio_aceito` não significa entrega. No Linux, um `sendto` para uma porta
  UDP sem ninguém escutando é aceito sem erro, então a falha só aparece pela
  ausência de `recebido` no log do receptor.
- Não há confirmação (ACK) nem reenvio automático. Um pacote perdido fica perdido.
- A topologia é fixa, sem descoberta de rotas. A redundância vem só de o sensor
  enviar sempre pelos dois caminhos.
- Todos os processos usam o mesmo relógio, o que torna os horários dos logs
  comparáveis entre nós. Numa rede real isso exigiria sincronização.
- O controle de duplicatas fica só na memória de cada processo: reiniciar um
  nó apaga o que ele já tinha encaminhado.
