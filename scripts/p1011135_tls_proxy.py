"""P10.1.13.5 - proxy HTTPS de TESTE que imita o Tailscale Serve: termina TLS (certificado autoassinado gerado na hora, nunca
versionado), repassa ao backend em 127.0.0.1 preservando o Host e acrescentando X-Forwarded-*/Tailscale-User-Login, com streaming (SSE).
  python scripts/p1011135_tls_proxy.py --listen 8872 --target 8871 --host orbita-test.example --certdir <pasta>
Nada é exposto: escuta só em 127.0.0.1. Sem Funnel, sem tailnet real."""
import argparse
import datetime
import os

import httpx
import uvicorn
from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID
from starlette.applications import Starlette
from starlette.responses import StreamingResponse
from starlette.routing import Route

ap = argparse.ArgumentParser()
ap.add_argument("--listen", type=int, default=8872)
ap.add_argument("--target", type=int, default=8871)
ap.add_argument("--host", default="orbita-test.example")
ap.add_argument("--certdir", required=True)
A = ap.parse_args()
os.makedirs(A.certdir, exist_ok=True)
key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, A.host)])
now = datetime.datetime.now(datetime.timezone.utc)
cert = (x509.CertificateBuilder().subject_name(name).issuer_name(name).public_key(key.public_key()).serial_number(x509.random_serial_number())
        .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=2))
        .add_extension(x509.SubjectAlternativeName([x509.DNSName(A.host)]), critical=False).sign(key, hashes.SHA256()))
kf, cf = os.path.join(A.certdir, "k.pem"), os.path.join(A.certdir, "c.pem")
open(kf, "wb").write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption()))
open(cf, "wb").write(cert.public_bytes(serialization.Encoding.PEM))
client = httpx.AsyncClient(base_url=f"http://127.0.0.1:{A.target}", timeout=None)
HOP = {"connection", "keep-alive", "transfer-encoding", "te", "trailer", "upgrade", "proxy-authorization", "proxy-authenticate", "content-length", "host"}


async def proxy(request):
    h = [(k, v) for k, v in request.headers.items() if k.lower() not in HOP]
    h += [("host", request.headers.get("host", "")), ("x-forwarded-for", "100.64.0.9"), ("x-forwarded-proto", "https"),
          ("tailscale-user-login", "teste@example.invalid")]
    req = client.build_request(request.method, request.url.path + ("?" + request.url.query if request.url.query else ""),
                               headers=h, content=request.stream())
    r = await client.send(req, stream=True)
    resp = StreamingResponse(r.aiter_raw(), status_code=r.status_code, background=None)
    resp.raw_headers = [(k.lower().encode(), v.encode()) for k, v in r.headers.multi_items() if k.lower() not in HOP]
    return resp

app = Starlette(routes=[Route("/{p:path}", proxy, methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS", "HEAD"])])
uvicorn.run(app, host="127.0.0.1", port=A.listen, ssl_keyfile=kf, ssl_certfile=cf, log_level="warning")
