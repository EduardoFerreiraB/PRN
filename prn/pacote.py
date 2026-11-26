import json
import math

CAMPOS = ("origem", "destino", "sequencia", "ttl", "temperatura_c")


def montar(origem, destino, sequencia, ttl, temperatura_c):
    return {"origem": origem, "destino": destino, "sequencia": sequencia,
            "ttl": ttl, "temperatura_c": temperatura_c}


def serializar(pacote):
    return json.dumps(pacote).encode("utf-8")


def _inteiro(valor):
    return isinstance(valor, int) and not isinstance(valor, bool)


def validar(dados, destino_esperado="C"):
    try:
        pacote = json.loads(dados.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return None, "não é JSON UTF-8 válido"
    if not isinstance(pacote, dict):
        return None, "JSON não é um objeto"

    faltando = [c for c in CAMPOS if c not in pacote]
    if faltando:
        return None, "campo faltando: " + ", ".join(faltando)
    extras = [c for c in pacote if c not in CAMPOS]
    if extras:
        return None, "campo extra: " + ", ".join(extras)

    if not isinstance(pacote["origem"], str):
        return None, "origem não é texto"
    if not isinstance(pacote["destino"], str):
        return None, "destino não é texto"
    if not _inteiro(pacote["sequencia"]) or pacote["sequencia"] < 1:
        return None, "sequencia deve ser inteiro >= 1"
    if not _inteiro(pacote["ttl"]):
        return None, "ttl não é inteiro"
    if pacote["ttl"] < 0:
        return None, "ttl negativo"
    temp = pacote["temperatura_c"]
    if isinstance(temp, bool) or not isinstance(temp, (int, float)) or not math.isfinite(temp):
        return None, "temperatura_c não é número finito"
    if pacote["destino"] != destino_esperado:
        return None, f"destino {pacote['destino']} diferente de {destino_esperado}"
    return pacote, None


def campos_legiveis(dados):
    try:
        pacote = json.loads(dados.decode("utf-8"))
    except (UnicodeDecodeError, ValueError, RecursionError):
        return {}
    if not isinstance(pacote, dict):
        return {}
    return {c: pacote[c] for c in ("origem", "sequencia", "ttl") if c in pacote}
