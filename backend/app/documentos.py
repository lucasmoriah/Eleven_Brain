"""Análise de documentos enviados: o texto é dividido em trechos e vetorizado; imagens vão para um bucket
(S3 se DOCS_BUCKET estiver definido, senão pasta local) e são analisadas separadamente por IA de visão."""
import base64
import io
import math
import os
import re
import time
import uuid

from . import bedrock, guardrails, ia, pipeline, store

BUCKET = os.environ.get("DOCS_BUCKET")
LOCAL_BUCKET = os.path.join(os.path.dirname(__file__), "..", ".local_bucket")
IMAGENS = {"png": "png", "jpg": "jpeg", "jpeg": "jpeg", "webp": "webp", "gif": "gif"}
MAX_BYTES = 3 * 1024 * 1024
MAX_TRECHOS = 60
BLOCO = 8  # trechos por item gravado: mantém cada item bem abaixo do limite de 400 KB do DynamoDB
PROMPT_IMAGEM = ("Descreva em português, de forma objetiva, o que este documento ou imagem mostra para uma triagem jurídica: tipo de documento, "
                 "datas, valores e partes visíveis. Transcreva o texto legível. Não invente o que não estiver visível; diga o que está ilegível.")


def _guardar(chave, dados, mime):
    if BUCKET:
        import boto3
        boto3.client("s3").put_object(Bucket=BUCKET, Key=chave, Body=dados, ContentType=mime, ServerSideEncryption="AES256")
        return f"s3://{BUCKET}/{chave}"
    caminho = os.path.join(LOCAL_BUCKET, chave)
    os.makedirs(os.path.dirname(caminho), exist_ok=True)
    with open(caminho, "wb") as f:
        f.write(dados)
    return f"local://{chave}"


def _texto_pdf(dados):
    try:
        import pypdf
    except ImportError:
        return None
    return "\n".join(p.extract_text() or "" for p in pypdf.PdfReader(io.BytesIO(dados)).pages)


def _trechos(texto, tam=700):
    """Divide o texto em trechos de até ~`tam` caracteres, sem descartar nada."""
    partes, atual = [], ""
    for par in re.split(r"\n\s*\n|\n|(?<=[.!?;])\s+", re.sub(r"[ \t]+", " ", texto).strip()):
        while len(par) > tam:
            corte = par.rfind(" ", 0, tam)
            corte = corte if corte > tam // 2 else tam
            if atual.strip():
                partes.append(atual.strip())
                atual = ""
            partes.append(par[:corte].strip())
            par = par[corte:].strip()
        if atual and len(atual) + len(par) > tam:
            partes.append(atual.strip())
            atual = ""
        atual += par + " "
    if atual.strip():
        partes.append(atual.strip())
    return partes


def _vetor_termos(texto):
    v = {}
    for t in pipeline._termos(texto):
        v[t] = v.get(t, 0) + 1
    return v


def vetorizar(textos, tipo="search_document"):
    """Embeddings do Bedrock com IA ativa; no modo demonstração, vetor de frequência de termos (determinístico)."""
    if ia.ativo():
        try:
            return "embedding", [[round(x, 4) for x in e] for e in bedrock.embed(textos, tipo)]
        except Exception:
            pass
    return "termos", [_vetor_termos(t) for t in textos]


def _sim(a, b):
    if isinstance(a, dict) != isinstance(b, dict):
        return 0.0
    if isinstance(a, dict):
        num = sum(v * b.get(k, 0) for k, v in a.items())
        na, nb = math.sqrt(sum(v * v for v in a.values())), math.sqrt(sum(v * v for v in b.values()))
    else:
        num = sum(x * y for x, y in zip(a, b))
        na, nb = math.sqrt(sum(x * x for x in a)), math.sqrt(sum(y * y for y in b))
    return num / (na * nb) if na and nb else 0.0


def _analisar_imagem(dados, fmt):
    # Não há como mascarar dados pessoais nos pixels: a imagem só vai à IA de visão se ANALISE_IMAGENS=1.
    if os.environ.get("ANALISE_IMAGENS") != "1":
        return None, "Imagem guardada no bucket privado. Ela não é enviada à IA, porque dados pessoais na imagem não podem ser ocultados: confira a imagem manualmente."
    if not ia.ativo():
        return None, "Imagem guardada no bucket. Análise por IA de visão indisponível no modo demonstração: confira a imagem manualmente."
    try:
        r = bedrock.client().converse(modelId=bedrock.MODEL_REDACAO, inferenceConfig={"maxTokens": 600, "temperature": 0},
                                      messages=[{"role": "user", "content": [{"image": {"format": fmt, "source": {"bytes": dados}}}, {"text": PROMPT_IMAGEM}]}])
        return "".join(b.get("text", "") for b in r["output"]["message"]["content"]), None
    except Exception as e:
        return None, f"Imagem guardada no bucket, mas a análise por IA falhou ({str(e)[:80]}). Confira manualmente."


def enviar(body, usuario=None):
    nome = os.path.basename(body.get("nome") or "documento")
    ext = nome.rsplit(".", 1)[-1].lower() if "." in nome else ""
    try:
        dados = base64.b64decode(body.get("conteudo_base64") or "", validate=True)
    except Exception:
        raise ValueError("conteúdo do arquivo inválido")
    if not dados:
        raise ValueError("arquivo vazio")
    if len(dados) > MAX_BYTES:
        raise ValueError("arquivo maior que 3 MB")
    did = "D" + uuid.uuid4().hex[:8]
    doc = {"id": did, "nome": nome, "enviado_em": time.strftime("%Y-%m-%dT%H:%M:%S"), "enviado_por": usuario, "tamanho": len(dados),
           "trechos": [], "imagens": [], "lacunas": [], "vetorizacao": None}
    texto = ""
    if ext in IMAGENS:
        local = _guardar(f"{did}/{nome}", dados, f"image/{IMAGENS[ext]}")
        analise, lacuna = _analisar_imagem(dados, IMAGENS[ext])
        doc["tipo"] = "imagem"
        doc["imagens"].append({"arquivo": local, "analise": analise, "status": "analisada" if analise else "pendente"})
        if lacuna:
            doc["lacunas"].append(lacuna)
        texto = analise or ""
    elif ext == "pdf":
        doc["tipo"] = "pdf"
        doc["arquivo"] = _guardar(f"{did}/{nome}", dados, "application/pdf")
        texto = _texto_pdf(dados)
        if texto is None:
            doc["lacunas"].append("Leitor de PDF indisponível neste ambiente: o texto não foi extraído.")
        elif len(texto.strip()) < 40:
            doc["lacunas"].append("PDF sem texto legível (provavelmente digitalizado). Envie as páginas como imagem para análise separada.")
        texto = texto or ""
    elif ext in ("txt", "md", "csv", "json", "eml", ""):
        doc["tipo"] = "texto"
        texto = dados.decode("utf-8", "ignore")
    else:
        raise ValueError("formato não aceito: envie PDF, texto (.txt, .md, .csv) ou imagem (.png, .jpg, .webp)")
    # Guardrails: só o texto mascarado é vetorizado e guardado; o original fica apenas no bucket privado.
    if guardrails.injecao(texto):
        doc["lacunas"].append("O documento contém texto que parece instrução para a IA. Ele foi tratado só como dado; confira o conteúdo com o supervisor.")
    doc["dados_ocultados"] = {}
    texto = guardrails.mascarar(texto, doc["dados_ocultados"])
    for im in doc["imagens"]:
        im["analise"] = guardrails.mascarar(im["analise"])
    partes = _trechos(texto) if texto.strip() else []
    if len(partes) > MAX_TRECHOS:
        doc["lacunas"].append(f"Documento longo: só os {MAX_TRECHOS} primeiros trechos de {len(partes)} foram analisados. Divida o arquivo para analisar o restante.")
        partes = partes[:MAX_TRECHOS]
    if partes:
        doc["vetorizacao"], vetores = vetorizar(partes)
        doc["modelo_embed"] = bedrock.MODEL_EMBED if doc["vetorizacao"] == "embedding" else None
        doc["trechos"] = [{"n": i + 1, "texto": p, "vetor": v, "origem": "análise da imagem" if doc["tipo"] == "imagem" else "texto"}
                          for i, (p, v) in enumerate(zip(partes, vetores))]
    # Os trechos (com vetores) são gravados em blocos separados do registro do documento.
    for b in range(0, len(doc["trechos"]), BLOCO):
        store.put(f"doctrechos#{did}#{b // BLOCO}", doc["trechos"][b:b + BLOCO])
    store.put(f"doc#{did}", {**doc, "trechos": [], "blocos": -(-len(doc["trechos"]) // BLOCO)})
    return resumo(doc)


def resumo(doc):
    return {**{k: doc[k] for k in ("id", "nome", "tipo", "enviado_em", "tamanho", "imagens", "lacunas", "vetorizacao", "dados_ocultados")},
            "n_trechos": len(doc["trechos"]), "previa": (doc["trechos"][0]["texto"][:240] if doc["trechos"] else None)}


def obter(did, usuario=None):
    """Só quem enviou o documento pode consultá-lo."""
    d = store.get(f"doc#{did}")
    if not d or d.get("enviado_por") != usuario:
        return None
    for b in range(d.get("blocos", 0)):
        d["trechos"] += store.get(f"doctrechos#{did}#{b}") or []
    return d


def texto_completo(ids, usuario=None):
    return "\n".join(t["texto"] for d in (obter(i, usuario) for i in ids) if d for t in d["trechos"])


def buscar(pergunta, ids, usuario=None, k=3, minimo=0.08):
    """Trechos dos documentos enviados mais próximos da pergunta."""
    docs = [d for d in (obter(i, usuario) for i in ids) if d]
    achados = []
    q_emb, q_termos = None, _vetor_termos(pergunta)
    for d in docs:
        # embedding só é comparado com consulta do mesmo modelo; nos demais casos, termos do próprio trecho
        usar_emb = d["vetorizacao"] == "embedding" and bedrock.mesmo_modelo(d.get("modelo_embed"))
        if usar_emb and q_emb is None:
            modo, v = vetorizar([pergunta], "search_query")
            q_emb = v[0] if modo == "embedding" else False
        for t in d["trechos"]:
            if usar_emb and q_emb:
                s = _sim(q_emb, t["vetor"])
            else:
                s = _sim(q_termos, t["vetor"] if isinstance(t["vetor"], dict) else _vetor_termos(t["texto"]))
            achados.append({"fonte": f"doc:{d['id']}#{t['n']}", "documento": d["nome"], "texto": t["texto"], "origem": t["origem"],
                            "similaridade": round(s, 3)})
    achados = sorted([a for a in achados if a["similaridade"] >= minimo], key=lambda a: -a["similaridade"])[:k]
    return achados, [f"{d['nome']}: {l}" for d in docs for l in d["lacunas"]]


def fonte(fid, usuario=None):
    did, _, n = fid.split(":", 1)[1].partition("#")
    d = obter(did, usuario)
    if not d:
        return None
    t = next((x for x in d["trechos"] if str(x["n"]) == n), None)
    det = {"Arquivo": d["nome"], "Tipo": d["tipo"], "Enviado em": d["enviado_em"], "Trechos vetorizados": f"{len(d['trechos'])} ({d['vetorizacao'] or '—'})"}
    if d["imagens"]:
        det["Imagem no bucket"] = "; ".join(f"{i['arquivo']} ({i['status']})" for i in d["imagens"])
    if d.get("dados_ocultados"):
        det["Dados pessoais ocultados"] = ", ".join(f"{k} ({v})" for k, v in d["dados_ocultados"].items())
    if d["lacunas"]:
        det["Lacunas"] = " ".join(d["lacunas"])
    return {"tipo": "documento enviado", "id": fid, "titulo": f"{d['nome']}" + (f" — trecho {n}" if t else ""), "data": d["enviado_em"][:10],
            "conteudo": t["texto"] if t else (d["trechos"][0]["texto"] if d["trechos"] else "Sem texto extraído."), "detalhes": det, "enviado": True}
