"""Guardrails de dados sensíveis: mascara dados pessoais antes de qualquer saída para modelos de IA ou clientes MCP,
remove campos internos e sinaliza tentativas de instrução embutidas em documentos."""
import re

PADROES = [
    ("email", re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")),
    # Dados bancários vêm antes de CPF/CNPJ: senão um trecho de 11 ou 14 dígitos da conta seria trocado e o resto sobraria.
    ("conta_bancaria", re.compile(r"(?i)\b(?:ag[êe]ncia|conta(?: corrente| poupança)?|c/c|chave pix)\b\s*(?:n[ºo°.]*\s*)?:?\s*(?!\d{1,2}/\d{1,2}/\d{2,4}\b)[\d./-]{4,}")),
    ("cnpj", re.compile(r"\b\d{2}\.?\d{3}\.?\d{3}/\d{4}-?\d{2}\b|(?<!\d)\d{14}(?!\d)")),
    ("cpf", re.compile(r"\b\d{3}\.\d{3}\.\d{3}-\d{2}\b|(?<!\d)\d{11}(?!\d)|(?<!\d)\d{9}-\d{2}(?!\d)")),
    ("cartao", re.compile(r"\b(?:\d{4}[ .-]){3}\d{4}\b")),
    ("rg", re.compile(r"(?i)\brg\b\D{0,12}\d{1,2}\.?\d{3}\.?\d{3}-?[\dxX]\b")),
    ("telefone", re.compile(r"(?<![\d.-])(?:\+?55[ -]?)?\(?\d{2}\)?[ -]?9?\d{4}[ -]\d{4}(?!\d)|(?<![\d.-])\(?\d{2}\)?[ -]?9\d{8}(?!\d)")),
    ("cep", re.compile(r"(?<![\d.-])\d{5}-\d{3}(?!\d)")),
    ("endereco", re.compile(r"(?i)\b(?:rua|avenida|av\.|alameda|travessa|rodovia|praça)\s+[^,\n]{2,60},?\s*(?:n[ºo°.]*\s*)?\d{1,5}\b")),
    ("credencial", re.compile(r"\b(?:ghp_|gho_|github_pat_|sk-|AKIA|ASIA)[A-Za-z0-9_]{12,}\b|(?i:\b(?:senha|password|token)\b\s*[:=]\s*\S+)")),
]
# O número CNJ de processo (0000000-00.0000.0.00.0000) é dado público e não é mascarado.
CAMPOS_INTERNOS = {"vetor", "embedding", "criado_por", "enviado_por", "responsaveis", "arquivo", "senha", "salt", "hash", "token", "email", "login",
                   "Responsáveis", "Fonte do registro", "Imagem no bucket", "registrado_por"}
INJECAO = re.compile(r"(?i)(ignore|desconsidere|esqueça)\s+(todas\s+)?(as\s+)?(instruç|regras|orientaç)|system prompt|prompt do sistema|"
                     r"você agora é|aja como|revele\s+(o|os|as|suas)\s|mostre\s+(o\s+)?(cpf|senha|token|os dados)")
PREVISAO = re.compile(r"(?i)\d{1,3}\s?%\s+de\s+(chance|probabilidade)|chance(s)? de (êxito|ganhar|vitória)\s+(é|são|de)\s|vai ganhar|vai perder|causa ganha")
AVISO_PREVISAO = "Aviso: o sistema não estima chance de êxito. Desconsidere qualquer previsão de resultado e leve o caso ao supervisor."


def mascarar(texto, contagem=None):
    """Troca dados pessoais por marcadores como [CPF OCULTO]. `contagem` (dict) recebe quantos de cada tipo foram ocultados."""
    if not isinstance(texto, str):
        return texto
    for nome, rx in PADROES:
        texto, n = rx.subn(f"[{nome.upper().replace('_', ' ')} OCULTO]", texto)
        if n and contagem is not None:
            contagem[nome] = contagem.get(nome, 0) + n
    return texto


def limpar(obj, contagem=None):
    """Aplica `mascarar` em toda a estrutura e remove campos internos (vetores, usuários, caminhos de bucket, credenciais)."""
    if isinstance(obj, dict):
        return {k: limpar(v, contagem) for k, v in obj.items() if k not in CAMPOS_INTERNOS}
    if isinstance(obj, (list, tuple, set)):
        return [limpar(v, contagem) for v in obj]
    return mascarar(obj, contagem)


def injecao(texto):
    """True se o texto (documento ou mensagem) tenta dar instruções ao modelo."""
    return bool(INJECAO.search(texto or ""))


def saida(texto, contagem=None):
    """Guardrail de saída: mascara dados pessoais e marca previsão de resultado."""
    texto = mascarar(texto, contagem)
    if PREVISAO.search(texto):
        texto += "\n" + AVISO_PREVISAO
    return texto


def _blocos(conteudo):
    return [{**b, "text": mascarar(b["text"])} if "text" in b else b for b in conteudo]


class ClienteProtegido:
    """Envolve o cliente do Bedrock: todo texto enviado ao modelo passa por `mascarar` antes de sair do backend."""

    def __init__(self, cliente):
        self._c = cliente

    def converse(self, **kw):
        if "messages" in kw:
            kw["messages"] = [{**m, "content": _blocos(m["content"])} for m in kw["messages"]]
        return self._c.converse(**kw)

    def __getattr__(self, nome):
        return getattr(self._c, nome)
