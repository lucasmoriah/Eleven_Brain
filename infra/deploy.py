"""Deploy do Eleven Brain na AWS (us-east-1): python infra/deploy.py
Cria/atualiza: DynamoDB, role IAM, Lambda (API) com Function URL, bucket S3 e CloudFront (front + /api)."""
import io
import json
import mimetypes
import os
import subprocess
import sys
import tempfile
import time
import zipfile

import boto3

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
REGION = "us-east-1"
NAME = "eleven-brain"
s = boto3.Session(region_name=REGION)
acct = s.client("sts").get_caller_identity()["Account"]
iam, lam, ddb, s3, cf = (s.client(x) for x in ("iam", "lambda", "dynamodb", "s3", "cloudfront"))
BUCKET = f"{NAME}-site-{acct}"
DOCS_BUCKET = f"{NAME}-docs-{acct}"
ROLE = "ElevenBrainLambdaRole"


def table():
    try:
        ddb.describe_table(TableName=NAME)
    except ddb.exceptions.ResourceNotFoundException:
        ddb.create_table(TableName=NAME, BillingMode="PAY_PER_REQUEST",
                         AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
                         KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}])
        ddb.get_waiter("table_exists").wait(TableName=NAME)
    print("dynamodb ok")


def role():
    trust = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"Service": "lambda.amazonaws.com"}, "Action": "sts:AssumeRole"}]}
    try:
        arn = iam.get_role(RoleName=ROLE)["Role"]["Arn"]
    except iam.exceptions.NoSuchEntityException:
        arn = iam.create_role(RoleName=ROLE, AssumeRolePolicyDocument=json.dumps(trust))["Role"]["Arn"]
        time.sleep(10)
    iam.put_role_policy(RoleName=ROLE, PolicyName="eleven-brain", PolicyDocument=json.dumps({"Version": "2012-10-17", "Statement": [
        {"Effect": "Allow", "Action": ["bedrock:InvokeModel", "bedrock:Converse"], "Resource": "*"},
        {"Effect": "Allow", "Action": ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:DeleteItem", "dynamodb:Scan"],
         "Resource": f"arn:aws:dynamodb:{REGION}:{acct}:table/{NAME}"},
        {"Effect": "Allow", "Action": ["s3:PutObject"], "Resource": f"arn:aws:s3:::{DOCS_BUCKET}/*"},
        {"Effect": "Allow", "Action": ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"], "Resource": "*"}]}))
    print("role ok")
    return arn


def package():
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(os.path.join(ROOT, "backend", "__init__.py"), "backend/__init__.py")
        for d, _, files in os.walk(os.path.join(ROOT, "backend", "app")):
            for f in files:
                if f.endswith((".py", ".json")) and "__pycache__" not in d:
                    p = os.path.join(d, f)
                    z.write(p, os.path.relpath(p, ROOT))
        # pypdf (Python puro) vai no pacote para ler o texto dos PDFs enviados.
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--no-deps", "--target", tmp, "pypdf"], check=True)
            for d, _, files in os.walk(tmp):
                for f in files:
                    if "__pycache__" not in d and ".dist-info" not in d:
                        p = os.path.join(d, f)
                        z.write(p, os.path.relpath(p, tmp))
    return buf.getvalue()


def function(role_arn):
    code = package()
    try:
        atual = lam.get_function_configuration(FunctionName=NAME).get("Environment", {}).get("Variables", {})
    except lam.exceptions.ResourceNotFoundException:
        atual = {}
    import secrets
    try:
        s3.head_bucket(Bucket=DOCS_BUCKET)
    except Exception:
        s3.create_bucket(Bucket=DOCS_BUCKET)
    s3.put_public_access_block(Bucket=DOCS_BUCKET, PublicAccessBlockConfiguration={
        "BlockPublicAcls": True, "IgnorePublicAcls": True, "BlockPublicPolicy": True, "RestrictPublicBuckets": True})
    env = {"Variables": {"TABLE_NAME": NAME, "DOCS_BUCKET": DOCS_BUCKET, "IA_PROVIDER": os.environ.get("IA_PROVIDER", "bedrock"),
                         "AUTH_SECRET": atual.get("AUTH_SECRET") or secrets.token_hex(32)}}
    for k in ("MODEL_EMBED", "MODEL_EXTRACAO", "MODEL_REDACAO", "ANALISE_IMAGENS"):  # opcionais, repassados se definidos no deploy
        if os.environ.get(k):
            env["Variables"][k] = os.environ[k]
    try:
        lam.get_function(FunctionName=NAME)
        lam.update_function_code(FunctionName=NAME, ZipFile=code)
        lam.get_waiter("function_updated_v2").wait(FunctionName=NAME)
        lam.update_function_configuration(FunctionName=NAME, Environment=env, Timeout=90, MemorySize=512)
    except lam.exceptions.ResourceNotFoundException:
        for _ in range(6):
            try:
                lam.create_function(FunctionName=NAME, Runtime="python3.12", Role=role_arn, Handler="backend.app.handler.lambda_handler",
                                    Code={"ZipFile": code}, Timeout=90, MemorySize=512, Environment=env)
                break
            except lam.exceptions.InvalidParameterValueException:
                time.sleep(5)
    lam.get_waiter("function_active_v2").wait(FunctionName=NAME)
    lam.get_waiter("function_updated_v2").wait(FunctionName=NAME)
    try:
        url = lam.get_function_url_config(FunctionName=NAME)["FunctionUrl"]
    except lam.exceptions.ResourceNotFoundException:
        url = lam.create_function_url_config(FunctionName=NAME, AuthType="NONE",
                                             Cors={"AllowOrigins": ["*"], "AllowMethods": ["*"], "AllowHeaders": ["*"]})["FunctionUrl"]
        lam.add_permission(FunctionName=NAME, StatementId="url", Action="lambda:InvokeFunctionUrl", Principal="*", FunctionUrlAuthType="NONE")
        try:
            lam.add_permission(FunctionName=NAME, StatementId="url-invoke", Action="lambda:InvokeFunction", Principal="*", InvokedViaFunctionUrl=True)
        except Exception as e:
            print("aviso permissão InvokeFunction:", e)
    print("lambda ok", url)
    return url


def site():
    subprocess.run(["npm", "run", "build"], cwd=os.path.join(ROOT, "frontend"), check=True, stdout=subprocess.DEVNULL)
    try:
        s3.head_bucket(Bucket=BUCKET)
    except Exception:
        s3.create_bucket(Bucket=BUCKET)
    dist = os.path.join(ROOT, "frontend", "dist")
    for d, _, files in os.walk(dist):
        for f in files:
            p = os.path.join(d, f)
            key = os.path.relpath(p, dist)
            ctype = mimetypes.guess_type(p)[0] or "application/octet-stream"
            cache = "no-cache" if key == "index.html" else "public, max-age=31536000"
            s3.upload_file(p, BUCKET, key, ExtraArgs={"ContentType": ctype, "CacheControl": cache})
    print("s3 ok")


def distribution(fn_url):
    lambda_host = fn_url.split("//")[1].strip("/")
    for d in cf.list_distributions().get("DistributionList", {}).get("Items", []):
        if d["Comment"] == NAME:
            cf.create_invalidation(DistributionId=d["Id"], InvalidationBatch={"Paths": {"Quantity": 1, "Items": ["/*"]}, "CallerReference": str(time.time())})
            return d["Id"], d["DomainName"]
    oac = cf.create_origin_access_control(OriginAccessControlConfig={
        "Name": f"{NAME}-oac-{int(time.time())}", "SigningProtocol": "sigv4", "SigningBehavior": "always", "OriginAccessControlOriginType": "s3"})["OriginAccessControl"]["Id"]
    cfg = {
        "CallerReference": str(time.time()), "Comment": NAME, "Enabled": True, "DefaultRootObject": "index.html", "PriceClass": "PriceClass_100",
        "Origins": {"Quantity": 2, "Items": [
            {"Id": "s3", "DomainName": f"{BUCKET}.s3.{REGION}.amazonaws.com", "OriginAccessControlId": oac, "S3OriginConfig": {"OriginAccessIdentity": ""}},
            {"Id": "api", "DomainName": lambda_host, "CustomOriginConfig": {"HTTPPort": 80, "HTTPSPort": 443, "OriginProtocolPolicy": "https-only",
                                                                         "OriginSslProtocols": {"Quantity": 1, "Items": ["TLSv1.2"]}, "OriginReadTimeout": 60}}]},
        "DefaultCacheBehavior": {"TargetOriginId": "s3", "ViewerProtocolPolicy": "redirect-to-https", "Compress": True,
                                 "CachePolicyId": "658327ea-f89d-4fab-a63d-7e88639e58f6"},
        "CacheBehaviors": {"Quantity": 1, "Items": [{"PathPattern": "/api/*", "TargetOriginId": "api", "ViewerProtocolPolicy": "redirect-to-https",
                                                     "AllowedMethods": {"Quantity": 7, "Items": ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"],
                                                                        "CachedMethods": {"Quantity": 2, "Items": ["GET", "HEAD"]}},
                                                     "CachePolicyId": "4135ea2d-6df8-44a3-9df3-4b5a84be39ad",
                                                     "OriginRequestPolicyId": "b689b0a8-53d0-40ab-baf2-68738e2966ac", "Compress": True}]},
        "CustomErrorResponses": {"Quantity": 2, "Items": [
            {"ErrorCode": 403, "ResponsePagePath": "/index.html", "ResponseCode": "200", "ErrorCachingMinTTL": 0},
            {"ErrorCode": 404, "ResponsePagePath": "/index.html", "ResponseCode": "200", "ErrorCachingMinTTL": 0}]},
    }
    d = cf.create_distribution(DistributionConfig=cfg)["Distribution"]
    s3.put_bucket_policy(Bucket=BUCKET, Policy=json.dumps({"Version": "2012-10-17", "Statement": [{
        "Effect": "Allow", "Principal": {"Service": "cloudfront.amazonaws.com"}, "Action": "s3:GetObject", "Resource": f"arn:aws:s3:::{BUCKET}/*",
        "Condition": {"StringEquals": {"AWS:SourceArn": d["ARN"]}}}]}))
    return d["Id"], d["DomainName"]


if __name__ == "__main__":
    table()
    url = function(role())
    site()
    did, domain = distribution(url)
    out = {"app": f"https://{domain}", "api_direta": url, "distribution_id": did, "bucket": BUCKET}
    json.dump(out, open(os.path.join(ROOT, "infra", "outputs.json"), "w"), indent=1)
    print(json.dumps(out, indent=1))
    sys.exit(0)
