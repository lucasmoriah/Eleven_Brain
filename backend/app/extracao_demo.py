"""Extração determinística por palavras-chave (modo demonstração, sem IA)."""
import re
import unicodedata


def _n(s):
    return unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()


TIPOS = [
    ("consumidor_negativacao", r"negativ|serasa|spc|nome sujo"),
    ("consumidor_produto_defeito", r"defeito|parou de funcionar|assistencia tecnica"),
    ("consumidor_bancario", r"tarifa|desconto.*conta|pacote de servic"),
    ("locacao_inadimplencia", r"aluguel|inquilin|locador|locatari|despejo"),
    ("alimentos", r"pensao|alimentos"),
    ("guarda", r"\b(a|de|da|pela|sobre) guarda\b(?! (municipal|civil|patrimonial|noturna|portuaria|d[oae]s? (contrato|documento|recibo|comprovante|chave)))|guarda (compartilhada|unilateral)|guarda.{0,40}(filh|crianca|menor|net[oa])|(filh|crianca|menor|net[oa]).{0,40}guarda"),
    ("vinculo_empregaticio", r"sem carteira|sem registro|vinculo"),
    ("verbas_rescisorias", r"rescis|demitid|dispensad|verbas"),
    ("previdenciario", r"inss|beneficio|aposentadoria"),
]
DOCS = [
    ("contrato_locacao", r"contrato"), ("notificacao_recebida", r"notifica"), ("mandado_citacao", r"citac|oficial de justica"),
    ("comprovantes_pagamento", r"comprovantes? de pagamento|recibos"), ("conversas_acordo", r"whatsapp|conversas"),
    ("print_negativacao", r"print|certidao da negativ"), ("protocolos_atendimento", r"protocolo"), ("nota_fiscal", r"nota fiscal"),
    ("fotos_defeito", r"fotos|video"), ("carteira_trabalho", r"carteira de trabalho|ctps"), ("holerites", r"holerite"),
    ("termo_rescisao", r"termo de rescis"), ("certidao_nascimento", r"certidao de nascimento"),
]


def extrair(texto):
    t = _n(texto)
    tipo = next((k for k, rx in TIPOS if re.search(rx, t)), "outro")
    area = {"locacao_inadimplencia": "Cível", "alimentos": "Família", "guarda": "Família", "verbas_rescisorias": "Trabalhista",
            "vinculo_empregaticio": "Trabalhista", "previdenciario": "Previdenciário"}.get(tipo, "Consumidor" if tipo.startswith("consumidor") else "Outros")
    if tipo == "locacao_inadimplencia":
        polo = "locador" if re.search(r"sou (o |a )?(locador|proprietari)|meu inquilino|minha inquilina", t) else "locatario" if re.search(r"inquilin|locatari|aluguel atrasad|meu aluguel", t) else "indefinido"
    else:
        polo = {"alimentos": "alimentando", "verbas_rescisorias": "trabalhador", "vinculo_empregaticio": "trabalhador"}.get(tipo, "autor" if tipo != "outro" else "indefinido")
    c = {"area": area, "tema": tipo.replace("_", " "), "tipo_demanda": tipo, "polo_assistido": polo, "trechos": {}}
    if re.search(r"citac|oficial de justica|fui citad", t):
        c["citacao_judicial"] = True
    elif re.search(r"vao entrar|ameac|ainda nao (ha|existe) processo", t):
        c["citacao_judicial"] = False
    if "notifica" in t:
        c["notificacao_extrajudicial"] = True
    if re.search(r"verbal|de boca", t):
        c["contrato"] = "verbal"
    elif re.search(r"contrato escrito|tenho o contrato", t):
        c["contrato"] = "escrito"
    if "fiador" in t:
        c["garantia"] = "fiador"
    elif "caucao" in t:
        c["garantia"] = "caucao"
    elif re.search(r"sem garantia|sem fiador", t):
        c["garantia"] = "nenhuma"
    m = re.search(r"(\d+) mes", t)
    if m:
        c["meses_atraso"] = int(m.group(1))
    if re.search(r"nao reconhec|nunca contratei|nao devo", t):
        c["reconhece_divida"] = False
    elif re.search(r"reconhec|deixei de pagar|admit", t):
        c["reconhece_divida"] = True
    if re.search(r"whatsapp.*acord|acordo informal|combinamos", t):
        c["acordo_informal"] = True
    m = re.search(r"\b(?:[Ss]ra?|[Ss]enhora?)\.? ([A-Z][a-zà-ú]+ [A-Z][a-zà-ú]+)", texto)
    if m:
        c["parte_contraria_nome"] = m.group(1)
    c["documentos_mencionados"] = [d for d, rx in DOCS if re.search(rx, t) and not (d == "contrato_locacao" and tipo != "locacao_inadimplencia")]
    if c.get("contrato") == "verbal" and "contrato_locacao" in c["documentos_mencionados"]:
        c["documentos_mencionados"].remove("contrato_locacao")
    c["resumo"] = texto.strip().split(".")[0][:180]
    return c
