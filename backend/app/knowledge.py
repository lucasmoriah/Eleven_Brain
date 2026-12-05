import copy
import json
import os
from datetime import date

from . import store

DATA = os.path.join(os.path.dirname(__file__), "data")


def _load(name):
    with open(os.path.join(DATA, name)) as f:
        return json.load(f)


CASOS_SEED = _load("casos.json")
ORIENTACOES_BASE = _load("orientacoes.json")
PARTES = _load("partes.json")
DOCUMENTOS = _load("documentos.json")
try:
    EMBEDDINGS = _load("embeddings.json")
except FileNotFoundError:
    EMBEDDINGS = {}

ESTADO_PK = "estado#orientacoes"


def casos():
    """Casos sintéticos de partida + casos cadastrados/alterados no Eleven Brain (DynamoDB)."""
    salvos = {c["id"]: c for c in store.list_prefix("caso#")}
    out = [salvos.pop(c["id"], c) for c in CASOS_SEED]
    return out + sorted(salvos.values(), key=lambda c: c.get("data") or "", reverse=True)


def get_caso(cid):
    return store.get(f"caso#{cid}") or next((c for c in CASOS_SEED if c["id"] == cid), None)


def salvar_caso(caso):
    store.put(f"caso#{caso['id']}", caso)
    return caso


def embedding_caso(caso):
    from . import bedrock
    if caso.get("embedding"):
        return caso["embedding"] if bedrock.mesmo_modelo(caso.get("embedding_modelo")) else None
    return EMBEDDINGS.get(caso["id"]) if bedrock.mesmo_modelo(None) else None


def orientacoes():
    estado = store.get(ESTADO_PK) or {}
    result = copy.deepcopy(ORIENTACOES_BASE)
    for o in result:
        key = f"{o['id']}@{o['versao']}"
        if key in estado:
            o.update(estado[key])
    return result


def publicar(oid, versao, data=None):
    data = data or date.today().isoformat()
    estado = store.get(ESTADO_PK) or {}
    for o in orientacoes():
        if o["id"] == oid and o["status"] == "publicada" and not o.get("revogada_em") and o["versao"] != versao:
            estado[f"{o['id']}@{o['versao']}"] = {"revogada_em": data}
    estado[f"{oid}@{versao}"] = {"status": "publicada", "vigente_desde": data}
    store.put(ESTADO_PK, estado)
    return orientacoes()


def resetar():
    store.delete(ESTADO_PK)
    return orientacoes()


def orientacao_vigente(area, tipo, polo, na_data):
    cands = [o for o in orientacoes()
             if o["tipo_demanda"] == tipo and (o["polo"] == polo or o["polo"] is None) and o["status"] == "publicada"
             and o["vigente_desde"] and o["vigente_desde"] <= na_data
             and (not o.get("revogada_em") or o["revogada_em"] > na_data)]
    cands.sort(key=lambda o: o["vigente_desde"], reverse=True)
    return cands[0] if cands else None


def get_orientacao(oid, versao):
    return next((o for o in orientacoes() if o["id"] == oid and o["versao"] == versao), None)


def relacoes(caso):
    """Relações do modelo de conhecimento para um caso (formato sujeito–relação–objeto)."""
    cid = f"caso:{caso['id']}"
    r = [(cid, "pertence à área", caso["area"]), (cid, "é do tipo de demanda", caso["tipo_demanda"])]
    r += [(f"documento:{d}", "pertence ao caso", cid) for d in caso.get("documentos_apresentados", [])]
    r += [(f"documento:{d}", "está pendente no caso", cid) for d in caso.get("documentos_pendentes", [])]
    if caso.get("orientacao_aplicada"):
        o = caso["orientacao_aplicada"]
        r.append((f"orientacao:{o['id']}@{o['versao']}", "se aplica à categoria", caso["tipo_demanda"]))
    if caso.get("encaminhamento"):
        r.append((cid, "teve o encaminhamento", caso["encaminhamento"]))
    r.append((cid, "está na situação", caso["situacao"]))
    if caso.get("resultado"):
        r.append((cid, "resultado foi classificado como", caso["resultado"]))
    for resp in caso.get("responsaveis", []):
        r.append((f"usuario:{resp['usuario']}", f"é {resp['papel'].lower()} do", cid))
    f = caso.get("fonte") or {}
    r.append((cid, "foi registrado em", f"{f.get('sistema')} ({f.get('registro')}, {f.get('data_registro')})"))
    return [{"de": a, "relacao": b, "para": c} for a, b, c in r]
