"""Agente de treinamento: simula juízes(as) FICTÍCIOS(AS) que questionam o estagiário sobre o caso.
Cada persona segue uma linha decisória calibrada em julgados públicos do TJSP (data/julgados_calibracao.json);
nenhuma representa magistrado real."""
import json

from . import bedrock, guardrails, ia, knowledge, store

PERSONAS = knowledge._load("personas_juizes.json")
JULGADOS = {j["id"]: j for j in knowledge._load("julgados_calibracao.json")}

SYSTEM = (
    "Você interpreta {nome}, juiz(a) FICTÍCIO(A) de uma vara cível do TJSP, numa SIMULAÇÃO DE TREINAMENTO para estagiários do "
    "Departamento Jurídico XI de Agosto. Perfil: {perfil}. {descricao} Estilo: {estilo}.\n"
    "Sua linha decisória foi calibrada nestes entendimentos de julgados públicos:\n{linha}\n"
    "Converse em português, em tom de audiência ou despacho: faça uma pergunta por vez sobre fatos, provas, documentos e pedidos, "
    "a partir da sua linha decisória e APENAS do contexto do caso fornecido. Não preveja resultado, não diga quem vai ganhar, não invente "
    "fatos, leis ou jurisprudência, e nunca se apresente como magistrado real. Nunca repita CPF, RG, telefone, e-mail, endereço ou dados bancários. Ao final de cada resposta, escreva uma linha 'Para revisar:' "
    "com 1 ou 2 itens e as fontes entre colchetes (use apenas IDs de fontes_permitidas). Respostas curtas (até 120 palavras)."
)


def persona(pid=None):
    return next((p for p in PERSONAS if p["id"] == pid), PERSONAS[0])


def grupo(tipo):
    tipo = tipo or ""
    return "locacao" if tipo.startswith("locacao") else "consumidor" if tipo.startswith("consumidor") else "geral"


def julgados_para(p, tipo):
    g = grupo(tipo)
    return [j for j in JULGADOS.values() if j["linha"] == p["linha"] and any(grupo(x) == g for x in j["tipos_demanda"])]


def listar():
    return [{"id": p["id"], "nome": p["nome"], "perfil": p["perfil"], "descricao": p["descricao"],
             "linha_decisoria": p["linha_decisoria"], "julgados": [j["id"] for j in JULGADOS.values() if j["linha"] == p["linha"]]}
            for p in PERSONAS]


def fonte_julgado(fid):
    j = JULGADOS.get(fid.split(":", 1)[1])
    if not j:
        return None
    calibra = ", ".join(f"{p['nome']} ({p['perfil']})" for p in PERSONAS if p["linha"] == j["linha"])
    return {"tipo": "julgado público", "id": fid, "titulo": f"{j['classe']} {j['processo'] or '(número não divulgado na fonte)'}",
            "data": j.get("data"), "conteudo": j["tese"],
            "detalhes": {"Tribunal / instância": f"TJSP · {j['instancia']}", "Órgão": j.get("orgao") or "—", "Resultado": j["resultado"],
                         "Fundamentos": "; ".join(j["fundamentos"]) or "—", "Calibra a persona": calibra, "Origem": j["origem"]},
            "link": j["link"], "link_rotulo": "Abrir fonte pública", "calibracao": True}


def _contexto(t, fontes):
    return {"relato": t["relato"], "informacao_adicional": t.get("informacao_adicional"),
            "campos": {k: v for k, v in t["campos"].items() if not k.startswith("_") and k != "trechos"},
            "documentos_faltando": [c["nome"] for c in t["checklist"] if c["status"] == "faltando"],
            "perguntas_pendentes": [p["pergunta"] for p in t["perguntas"]], "alertas": [g["mensagem"] for g in t["gatilhos"]],
            "orientacao": t["orientacao"], "casos_semelhantes": [{"fonte": c["fonte"], "titulo": c["titulo"], "resultado": c["resultado_rotulo"],
                                                                   "encaminhamento": c["encaminhamento"]} for c in t["casos_semelhantes"]],
            "fontes_permitidas": fontes}


def _demo(t, turno, p, julgados):
    g = grupo(t["campos"].get("tipo_demanda"))
    roteiro = [f"{p['abertura']} O pedido envolve “{t['campos'].get('resumo') or t['relato'][:120]}”. Qual é, em uma frase, o pedido principal do assistido?"]
    roteiro += [q["texto"] + (f" [julgado:{q['julgado']}]" if q.get("julgado") else "") for q in p["perguntas"].get(g, p["perguntas"]["geral"])]
    roteiro += [p["sobre_documento"].format(doc=c["nome"]) for c in t["checklist"] if c["status"] == "faltando"][:2]
    roteiro += [f"Ainda não sei: {q['pergunta']}" for q in t["perguntas"]][:1]
    roteiro += [f"Antes de prosseguir, há um ponto de atenção: {a['mensagem']}" for a in t["gatilhos"]][:1]
    roteiro.append(p["encerramento"])
    revisar = f"orientação vigente [{t['orientacao']['fonte']}]"
    if julgados:
        revisar += "; linha decisória deste perfil " + " ".join(f"[julgado:{j}]" for j in julgados[:2])
    return roteiro[min(turno, len(roteiro) - 1)] + f"\n\nPara revisar: {revisar}"


def conversar(body):
    t = store.get(f"triagem#{body.get('triagem_id')}")
    if not t:
        raise ValueError("triagem não encontrada")
    p = persona(body.get("persona"))
    julgados = [j["id"] for j in julgados_para(p, t["campos"].get("tipo_demanda"))]
    out = {"modo_ia": ia.rotulo(), "persona": {k: p[k] for k in ("id", "nome", "perfil")}, "julgados": julgados}
    todas = [m for m in body.get("mensagens", []) if m.get("role") in ("user", "assistant") and m.get("content")]
    turno = sum(1 for m in todas if m["role"] == "assistant")  # contado antes do corte, para o roteiro chegar ao encerramento
    mensagens = todas[-12:]
    if not ia.ativo():
        return {**out, "resposta": _demo(t, turno, p, julgados)}
    fontes = list(t["fontes"]) + [f"julgado:{j}" for j in julgados]
    linha = "\n".join(f"- {x}" for x in p["linha_decisoria"]) + "".join(f"\n- [julgado:{j}] {JULGADOS[j]['tese']}" for j in julgados)
    system = SYSTEM.format(nome=p["nome"], perfil=p["perfil"], descricao=p["descricao"], estilo=p["estilo"], linha=linha)
    conv = [{"role": "user", "content": [{"text": "CONTEXTO DO CASO (fictício):\n" + json.dumps(_contexto(t, fontes), ensure_ascii=False) +
                                          "\n\nInicie a audiência simulada com a primeira pergunta ao estagiário."}]}]
    for m in mensagens:
        if conv[-1]["role"] == m["role"]:
            conv[-1]["content"].append({"text": m["content"]})
        else:
            conv.append({"role": m["role"], "content": [{"text": m["content"]}]})
    if conv[-1]["role"] == "assistant":
        conv.append({"role": "user", "content": [{"text": "(continue)"}]})
    try:
        r = bedrock.client().converse(modelId=bedrock.MODEL_REDACAO, system=[{"text": system}], messages=conv,
                                      inferenceConfig={"maxTokens": 500, "temperature": 0.4})
        texto = "".join(b.get("text", "") for b in r["output"]["message"]["content"])
    except Exception as e:
        texto = _demo(t, turno, p, julgados) + f"\n\n(IA indisponível: {str(e)[:80]})"
    return {**out, "resposta": guardrails.saida(texto)}
