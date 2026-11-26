import json
from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    host: str
    nos: dict  # nome -> {"porta", "recebe_de", "envia_para"}

    def endereco(self, no):
        return (self.host, self.nos[no]["porta"])

    def nome_por_endereco(self, addr):
        for nome in self.nos:
            if self.endereco(nome) == tuple(addr):
                return nome
        return None

    def envia_para(self, no):
        return list(self.nos[no]["envia_para"])

    def recebe_de(self, no):
        return list(self.nos[no]["recebe_de"])


def carregar_config(caminho="config.json"):
    dados = json.loads(Path(caminho).read_text(encoding="utf-8"))
    return Config(host=dados["host"], nos=dados["nos"])
