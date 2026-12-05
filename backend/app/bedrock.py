import json
import os

import boto3
from botocore.config import Config

from . import guardrails

REGION = os.environ.get("AWS_REGION", "us-east-1")
MODEL_EXTRACAO = os.environ.get("MODEL_EXTRACAO", "us.anthropic.claude-haiku-4-5-20251001-v1:0")
MODEL_REDACAO = os.environ.get("MODEL_REDACAO", "us.anthropic.claude-sonnet-4-6")
MODEL_EMBED = os.environ.get("MODEL_EMBED", "cohere.embed-multilingual-v3")

_client = None


def client():
    global _client
    if _client is None:
        _client = guardrails.ClienteProtegido(boto3.client("bedrock-runtime", region_name=REGION,
                                                           config=Config(read_timeout=50, retries={"max_attempts": 2})))
    return _client


def tool_call(model_id, system, user_text, tool_name, schema, max_tokens=1500):
    resp = client().converse(
        modelId=model_id,
        system=[{"text": system}],
        messages=[{"role": "user", "content": [{"text": user_text}]}],
        inferenceConfig={"maxTokens": max_tokens, "temperature": 0},
        toolConfig={
            "tools": [{"toolSpec": {"name": tool_name, "description": tool_name,
                                    "inputSchema": {"json": schema}}}],
            "toolChoice": {"tool": {"name": tool_name}},
        },
    )
    for block in resp["output"]["message"]["content"]:
        if "toolUse" in block:
            return block["toolUse"]["input"]
    raise RuntimeError("modelo não retornou a ferramenta esperada")


MODEL_EMBED_SEMENTE = "cohere.embed-multilingual-v3"  # modelo dos vetores de data/embeddings.json e dos gravados sem marca


def mesmo_modelo(modelo):
    """Vetores de modelos diferentes não são comparáveis, mesmo com a mesma dimensão."""
    return (modelo or MODEL_EMBED_SEMENTE) == MODEL_EMBED


def embed(texts, input_type):
    if MODEL_EMBED.startswith("amazon.titan-embed"):  # alternativa quando a conta não tem acesso ao Cohere
        return [json.loads(client().invoke_model(modelId=MODEL_EMBED, body=json.dumps({"inputText": guardrails.mascarar(t)}))["body"].read())["embedding"]
                for t in texts]
    body = json.dumps({"texts": [guardrails.mascarar(t) for t in texts], "input_type": input_type, "truncate": "END"})
    resp = client().invoke_model(modelId=MODEL_EMBED, body=body)
    return json.loads(resp["body"].read())["embeddings"]
