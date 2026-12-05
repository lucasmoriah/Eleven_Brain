# Eleven Brain — Cérebro DJ

Central de conhecimento para apoiar os estagiários do Departamento Jurídico XI de Agosto na triagem de novos casos (BLIS II).
**Protótipo acadêmico — todos os dados são fictícios.** O sistema é uma ferramenta de apoio: não decide casos, não estima chance de êxito e não substitui a análise do orientador.

- Ideia e plano: [docs/IDEIA.md](docs/IDEIA.md), [docs/PLANO.md](docs/PLANO.md)

## Stack (aproveitada do repositório)

- **Front:** React + Vite + Tailwind (`frontend/`), visual baseado nas telas de referência.
- **API:** Python sem framework (`backend/app`), roda como AWS Lambda ou servidor local.
- **Dados:** JSON versionado (`backend/app/data`) + DynamoDB (ou arquivo local) para cadastros, triagens e usuários.
- **IA (opcional):** Amazon Bedrock no backend (Claude Haiku 4.5 para extração, Claude Sonnet 4.6 para redação e juiz simulado, Cohere multilingual para embeddings).

## Rodar localmente

```bash
pip install boto3 pypdf                        # pypdf é opcional: lê o texto de PDFs enviados
python -m backend.local_server                 # API em http://localhost:8787/api (modo demonstração, sem IA)
cd frontend && npm install && npm run dev      # http://localhost:5173
```

Login de demonstração: **ESTAGIARIO1 / DJXI**. Também existem ESTAGIARIO2, ESTAGIARIO3, SUPERVISOR1 e ADMIN (senha DJXI) — troque as senhas na aba Gestão.

### Ativar IA real

| Variável | Valor | Efeito |
|---|---|---|
| `IA_PROVIDER` | `bedrock` | Usa Amazon Bedrock. Sem ela (padrão `demo`), as respostas são determinísticas e a interface mostra “Modo demonstração — sem IA ao vivo”. |
| credenciais AWS | perfil/variáveis padrão do boto3 | Necessárias só com `IA_PROVIDER=bedrock`, apenas no backend. |
| `AUTH_SECRET` | texto aleatório | Assina os tokens de login (no deploy é gerado automaticamente). |

Com `IA_PROVIDER=bedrock` o texto dos casos fictícios é enviado ao Amazon Bedrock (us-east-1), autorizado pela equipe para a demo. Nenhuma chave fica no front ou no repositório.

## Deploy na AWS

```bash
python infra/deploy.py      # DynamoDB, IAM, Lambda (IA_PROVIDER=bedrock), S3 e CloudFront
python -m backend.scripts.rodadas https://<url>/api   # roda as rodadas de demonstração e imprime a tabela de evidências
```

## Assistente (aba principal), documentos, juízes e guardrails

- **Assistente** (`/`, `POST /api/chat`): chat em que a IA responde consultando a camada de contexto (orientação vigente, alertas, casos semelhantes) e os documentos enviados. Cada resposta lista as fontes clicáveis; citações fora do contexto recuperado são descartadas. A **Central do DJ** (`/central`) reúne as telas anteriores.
- **Documentos** (`POST /api/documentos`, até 3 MB): o texto de PDF/TXT é dividido em trechos e vetorizado (embeddings do Bedrock com IA ativa; vetor de termos no modo demonstração). Imagens vão para um bucket (S3 privado e criptografado se `DOCS_BUCKET` estiver definido; pasta `backend/.local_bucket` localmente) e são tratadas à parte. Por padrão a imagem não é enviada à IA, porque dados pessoais nos pixels não podem ser mascarados; a análise por IA de visão só ocorre com `ANALISE_IMAGENS=1`. Sem análise, ou com PDF digitalizado, o sistema registra a lacuna em vez de inventar.
- **Juízes simulados** (`GET /api/juiz/personas`, `POST /api/juiz` com `persona`): quatro perfis **fictícios** (rigor probatório, formalista, conciliador, protetivo), calibrados em 33 julgados públicos do TJSP de locação e consumidor (`data/julgados_calibracao.json`, com link da fonte). Não representam magistrados reais; nomes de juízes e de partes não são guardados. As teses são resumos feitos para o projeto e devem ser conferidas na fonte.
- **Guardrails** (`backend/app/guardrails.py`): CPF, CNPJ, RG, telefone, e-mail, CEP, endereço, dados bancários, cartão e credenciais são mascarados antes de qualquer chamada ao Bedrock, no texto vetorizado dos documentos e nas respostas do chat e do juiz. Instruções embutidas em documentos ou perguntas são tratadas como dado e sinalizadas. Previsão de resultado na saída recebe aviso. Erros 500 não expõem detalhes internos. Limite: nomes de pessoas não são mascarados (a checagem de conflito de interesses depende deles) e o mascaramento é por padrões, não substitui revisão humana.
- **MCP** (`python -m backend.mcp_server`, configuração em `.mcp.json`): expõe a camada de contexto a qualquer IA compatível, **somente leitura**, com quatro ferramentas (`consultar_contexto`, `abrir_fonte`, `listar_orientacoes`, `personas_juiz`). Não há ferramenta de escrita, gestão de usuários, relatos ou documentos enviados; toda saída passa pelo mascaramento, campos internos (responsáveis, usuários, vetores, caminhos de bucket) são removidos e a auditoria guarda só metadados.
- **Evidência**: `python -m backend.scripts.rodadas` roda 8 rodadas (entrada, esperado, observado, fontes): 1 a 4 da triagem, 5 a 7 do assistente com documento e guardrails, 8 do MCP.

## O que é simulado

- Os registros imitam o Law Office (`fonte.sistema = "Law Office (simulado)"`). Não há conexão com Law Office, TJSP ou outros sistemas.
- 28 casos sintéticos de locação, consumo, família, trabalho e previdenciário, com casos concluídos e em andamento, resultados distintos, informação contraditória e amostras insuficientes.
- Orientações internas fictícias e versionadas (`orientacoes.json`), incluindo OI-PETICAO para conferir minutas.
- Estagiários e supervisores fictícios (Gestão), com responsáveis por caso (principal e apoio).

## Como os casos se relacionam

O modelo é simples e mostrado em “Relações no modelo de conhecimento”: caso → área/tipo; documento **pertence ao** caso ou **está pendente**; orientação **se aplica à** categoria; caso **teve o encaminhamento**; resultado **foi classificado como**; estagiário **é responsável** pelo caso; caso **foi registrado em** (fonte, data, responsável pelo registro).

## Como funciona a busca

1. **Recuperação (`POST /api/contexto`)**, separada da geração: extrai campos do relato (IA ou regras), aplica a orientação vigente na data, calcula documentos e perguntas pendentes, alertas (citação, conflito de interesses, contradições, relato insuficiente) e recupera casos semelhantes.
2. A semelhança combina campos estruturados (tipo, lado do assistido, citação, garantia…) e texto (embeddings ou termos em comum). A tela mostra os **motivos**, não só o índice.
3. Se houver menos de 2 casos pertinentes ou casos semelhantes com resultados opostos, o sistema avisa e recomenda revisão humana.
4. **Geração (`POST /api/triagem`)**: a IA redige apenas a partir do pacote recuperado; fontes não permitidas são descartadas.

Outras rotas: `POST /api/minuta` (conferência de minuta: requisitos do art. 319 do CPC, documentos pendentes, inconsistências com o registro), `POST /api/juiz` (agente de treino que simula uma juíza fictícia), `GET /api/indicadores`.

## Limitações dos indicadores

- Estatística descritiva dos registros sintéticos; não é estatística real do DJ.
- O denominador exclui casos em andamento e resultados indeterminados; acordos são uma categoria própria.
- Com menos de 5 casos comparáveis, nenhuma porcentagem é exibida.
- Frequência de documentos em casos favoráveis é correlação, não causa.
- Não há “probabilidade de vitória” para casos novos.

## Principais arquivos

`backend/app/pipeline.py` (recuperação + geração), `casos.py`, `minuta.py`, `juiz.py`, `indicadores.py`, `gestao.py` (login e permissões), `handler.py` (rotas), `backend/app/data/*.json`, `frontend/src/pages/*`, `infra/deploy.py`.
