import time
from datetime import date

from . import bedrock, gestao, ia, knowledge, pipeline

CAMPOS_FORM = ["area", "tipo_demanda", "polo_assistido", "titulo", "resumo_fatos", "questao_juridica", "documentos_apresentados",
               "documentos_pendentes", "encaminhamento", "situacao", "resultado", "responsaveis"]
SITUACOES = ["Em triagem", "Em andamento", "Concluído", "Arquivado"]
RESULTADOS = ["favoravel", "parcialmente_favoravel", "desfavoravel", "acordo", "indeterminado"]


def _resumo(c):
    return {"id": c["id"], "titulo": c["titulo"], "area": c["area"], "tipo_demanda": c["tipo_demanda"],
            "tipo_rotulo": pipeline.TIPO_ROTULO.get(c["tipo_demanda"], c["tipo_demanda"]), "situacao": c["situacao"],
            "resultado": c.get("resultado"), "resultado_rotulo": pipeline.RESULTADO_ROTULO.get(c.get("resultado"), c.get("resultado")),
            "data": c.get("data"), "resumo_fatos": c["resumo_fatos"], "encaminhamento": c.get("encaminhamento"),
            "responsaveis": [{"usuario": r["usuario"], "nome": gestao.nome_usuario(r["usuario"]), "papel": r["papel"]} for r in c.get("responsaveis", [])],
            "pendentes": len(c.get("documentos_pendentes") or []), "sintetico": c.get("sintetico", True), "ultima_triagem": c.get("ultima_triagem")}


def listar(q):
    out = []
    termo = (q.get("q") or "").lower()
    for c in knowledge.casos():
        if q.get("area") and c["area"] != q["area"]:
            continue
        if q.get("tipo_demanda") and c["tipo_demanda"] != q["tipo_demanda"]:
            continue
        if q.get("situacao") and c["situacao"] != q["situacao"]:
            continue
        if q.get("resultado") and (c.get("resultado") or "em_andamento") != q["resultado"]:
            continue
        if q.get("responsavel") and q["responsavel"] not in {r["usuario"] for r in c.get("responsaveis", [])}:
            continue
        if termo and termo not in " ".join([c["id"], c["titulo"], c["resumo_fatos"], c.get("questao_juridica") or "", c.get("encaminhamento") or ""]).lower():
            continue
        out.append(_resumo(c))
    return out


def detalhe(cid):
    c = knowledge.get_caso(cid)
    if not c:
        return None
    d = dict(c)
    d.pop("embedding", None)
    d.update(_resumo(c))
    d["documentos_apresentados_nomes"] = [knowledge.DOCUMENTOS.get(x, x) for x in c.get("documentos_apresentados", [])]
    d["documentos_pendentes_nomes"] = [knowledge.DOCUMENTOS.get(x, x) for x in c.get("documentos_pendentes", [])]
    d["relacoes"] = knowledge.relacoes(c)
    d["supervisor_nome"] = gestao.nome_usuario(c.get("supervisor")) if c.get("supervisor") else None
    return d


def salvar(body, usuario):
    for k in ("titulo", "resumo_fatos", "area"):
        if not (body.get(k) or "").strip():
            raise ValueError(f"campo obrigatório: {k}")
    if body.get("situacao", "Em triagem") not in SITUACOES:
        raise ValueError("situação inválida")
    if body.get("resultado") and body["resultado"] not in RESULTADOS:
        raise ValueError("resultado inválido")
    atual = knowledge.get_caso(body["id"]) if body.get("id") else None
    if atual:
        caso = dict(atual)
    else:
        n = 6000 + len(knowledge.casos())
        caso = {"id": f"DJ-{n}", "sintetico": True, "campos": {}, "documentos_solicitados_depois": [], "parte_contraria": None,
                "orientacao_aplicada": None, "retornos": None, "supervisor": "u-sup1", "data": date.today().isoformat(),
                "fonte": {"sistema": "Eleven Brain (cadastro)", "registro": None, "data_registro": date.today().isoformat(), "registrado_por": usuario}}
        caso["fonte"]["registro"] = caso["id"]
    for k in CAMPOS_FORM:
        if k in body:
            caso[k] = body[k]
    caso.setdefault("situacao", "Em triagem")
    caso.setdefault("tipo_demanda", "outro")
    caso.setdefault("polo_assistido", "indefinido")
    if not caso.get("responsaveis"):
        caso["responsaveis"] = [{"usuario": usuario, "papel": "Responsável principal"}]
    if caso.get("situacao") != "Concluído":
        caso["resultado"] = None
    caso["desfecho"] = caso.get("desfecho") or ""
    caso["atualizado_em"] = time.strftime("%Y-%m-%dT%H:%M:%S")
    caso["atualizado_por"] = usuario
    if ia.ativo():
        try:
            caso["embedding"] = [round(x, 5) for x in bedrock.embed([pipeline.texto_caso(caso)], "search_document")[0]]
        except Exception:
            caso.pop("embedding", None)
        caso["embedding_modelo"] = bedrock.MODEL_EMBED
    return knowledge.salvar_caso(caso)


def painel():
    cs = knowledge.casos()
    em_analise = [c for c in cs if c["situacao"] in ("Em triagem", "Em andamento")]
    recentes = sorted(cs, key=lambda c: c.get("atualizado_em") or c.get("data") or "", reverse=True)[:5]
    return {"total": len(cs), "em_analise": len(em_analise), "concluidos": sum(c["situacao"] == "Concluído" for c in cs),
            "pendencias": sum(len(c.get("documentos_pendentes") or []) for c in em_analise),
            "recentes": [_resumo(c) for c in recentes], "modo_ia": ia.rotulo()}
