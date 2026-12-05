import base64
import json
import traceback

from . import casos, chat, documentos, gestao, ia, indicadores, juiz, knowledge, minuta, pipeline, store


def _resp(status, body):
    return {"statusCode": status, "headers": {"Content-Type": "application/json; charset=utf-8"},
            "body": json.dumps(body, ensure_ascii=False, default=str)}


PERM_POST = {"/triagem": "criar_triagem", "/contexto": "criar_triagem", "/casos": "criar_triagem", "/minuta": "criar_triagem",
             "/juiz": "criar_triagem", "/chat": "criar_triagem", "/documentos": "criar_triagem", "/orientacoes/publicar": "publicar_orientacao", "/orientacoes/resetar": "publicar_orientacao"}


def route(method, path, body, query, headers=None):
    headers = {k.lower(): v for k, v in (headers or {}).items()}
    path = "/" + path.strip("/")
    if path.startswith("/api"):
        path = path[4:] or "/"
    if path == "/health":
        return 200, {"ok": True, "modo_ia": ia.rotulo()}
    if path == "/login" and method == "POST":
        return 200, gestao.login(body.get("usuario"), body.get("senha"))
    uid = gestao.validar_token((headers.get("authorization") or "").replace("Bearer ", ""))
    if not uid:
        return 401, {"erro": "Sessão expirada ou inválida. Faça login novamente."}
    if path == "/eu":
        u = gestao.usuario(uid)
        return 200, {"usuario": {k: u[k] for k in ("id", "login", "nome", "perfil", "classificacao")}, "permissoes": sorted(gestao.permissoes_de(uid)),
                     "estagiarios": [{"id": x["id"], "nome": x["nome"], "classificacao": x.get("classificacao"), "perfil": x["perfil"]}
                                     for x in gestao.config()["usuarios"] if x.get("ativo", True)], "modo_ia": ia.rotulo()}
    if path.startswith("/gestao"):
        if method == "GET":
            gestao.exigir(uid, "visualizar")
            return 200, gestao.publico(gestao.config())
        gestao.exigir(uid, "gerir_usuarios")
        acoes = {"/gestao/usuarios": lambda: gestao.salvar_usuario(body), "/gestao/usuarios/remover": lambda: gestao.remover_usuario(body["id"]),
                 "/gestao/perfis": lambda: gestao.salvar_perfil(body), "/gestao/perfis/remover": lambda: gestao.remover_perfil(body["nome"]),
                 "/gestao/elegibilidade": lambda: gestao.salvar_elegibilidade(body)}
        if path not in acoes:
            return 404, {"erro": "rota não encontrada"}
        return 200, acoes[path]()
    perm = (PERM_POST.get(path) or ("aprovar_revisao" if path.endswith("/aprovar") else "visualizar")) if method == "POST" else "visualizar"
    gestao.exigir(uid, perm)
    if path == "/painel":
        return 200, casos.painel()
    if path == "/casos" and method == "GET":
        return 200, casos.listar(query)
    if path == "/casos" and method == "POST":
        return 200, casos.detalhe(casos.salvar(body, uid)["id"])
    if path.startswith("/casos/"):
        d = casos.detalhe(path.split("/")[2])
        return (200, d) if d else (404, {"erro": "caso não encontrado"})
    if path == "/contexto" and method == "POST":
        ctx = pipeline.contexto(body)
        ctx["fontes"] = sorted(ctx["fontes"])
        return 200, ctx
    if path == "/triagem" and method == "POST":
        return 200, pipeline.triagem(body, uid)
    if path == "/minuta" and method == "POST":
        return 200, minuta.analisar(body)
    if path == "/juiz" and method == "POST":
        return 200, juiz.conversar(body)
    if path == "/chat" and method == "POST":
        return 200, chat.responder(body, uid)
    if path == "/documentos" and method == "POST":
        return 200, documentos.enviar(body, uid)
    if path == "/juiz/personas":
        return 200, juiz.listar()
    if path == "/indicadores":
        return 200, indicadores.calcular(query)
    if path.startswith("/triagens/") and path.endswith("/aprovar") and method == "POST":
        t = pipeline.aprovar(path.split("/")[2], uid, body.get("comentario", ""))
        return (200, t) if t else (404, {"erro": "não encontrada"})
    if path == "/triagens":
        return 200, pipeline.historico()
    if path.startswith("/triagens/"):
        t = store.get(f"triagem#{path.split('/')[2]}")
        return (200, t) if t else (404, {"erro": "não encontrada"})
    if path == "/fonte":
        fid = query.get("id", "")
        f = (juiz.fonte_julgado(fid) if fid.startswith("julgado:") else documentos.fonte(fid, uid) if fid.startswith("doc:")
             else pipeline.fonte(fid, query.get("triagem")))
        return (200, f) if f else (404, {"erro": "fonte não encontrada"})
    if path == "/orientacoes":
        return 200, [o for o in knowledge.orientacoes()]
    if path == "/orientacoes/publicar" and method == "POST":
        return 200, knowledge.publicar(body["id"], body["versao"], body.get("data"))
    if path == "/orientacoes/resetar" and method == "POST":
        return 200, knowledge.resetar()
    if path == "/catalogo":
        return 200, {"documentos": knowledge.DOCUMENTOS, "tipos": pipeline.TIPO_ROTULO, "areas": pipeline.AREAS,
                     "situacoes": casos.SITUACOES, "resultados": {k: pipeline.RESULTADO_ROTULO[k] for k in casos.RESULTADOS}}
    return 404, {"erro": f"rota não encontrada: {method} {path}"}


def lambda_handler(event, context):
    http = event.get("requestContext", {}).get("http", {})
    method = http.get("method", "GET")
    if method == "OPTIONS":
        return _resp(200, {})
    raw = event.get("body") or ""
    if event.get("isBase64Encoded"):
        raw = base64.b64decode(raw).decode()
    try:
        body = json.loads(raw) if raw else {}
        status, out = route(method, event.get("rawPath", "/"), body, event.get("queryStringParameters") or {}, event.get("headers") or {})
        return _resp(status, out)
    except PermissionError as e:
        return _resp(403, {"erro": str(e)})
    except (ValueError, KeyError) as e:
        return _resp(400, {"erro": str(e)})
    except Exception as e:
        traceback.print_exc()
        return _resp(500, {"erro": "Erro interno. Tente de novo ou avise o supervisor."})
