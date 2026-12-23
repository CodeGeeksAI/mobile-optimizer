"""Sign in with ChatGPT for local open-source clients, independent of Codex credentials.

https://developers.openai.com/siwc/token-sharing-open-source/sign-in
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import shutil
import subprocess
import tempfile
import time
import uuid
import webbrowser
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit

from mobopt import runlog
from mobopt.assistant.network import Failure, read_json

AUTH = "auth.openai.com"
RESOURCE = "https://api.openai.com/v1"
PERMISSION = "chatgpt.tokens.use.direct"
DYNAMIC = "dynamic_agent_client"


def _read(name):
    file = runlog.home() / "chatgpt" / name
    if not file.exists():
        return {}
    if file.is_symlink() or (os.name == "posix" and file.stat().st_mode & 0o077):
        raise Failure("credentials")
    return json.loads(file.read_text(encoding="utf-8"))


def _write(name, data):
    directory = runlog.home() / "chatgpt"
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=directory, mode="w", delete=False) as file:
        json.dump(data, file)
    os.replace(file.name, directory / name)


def _decode(value):
    return base64.urlsafe_b64decode(value + "=" * (-len(value) % 4))


def _verify_signature(key, signed, signature):
    # Let OpenSSL construct a public key from the two JWK public integers
    # and verify the signature. Never pass token contents as process arguments.
    openssl = shutil.which("openssl")
    if not openssl:
        raise Failure("prerequisite")
    with tempfile.TemporaryDirectory() as work:
        root = Path(work)
        n = _decode(key["n"]).hex()
        e = _decode(key["e"]).hex()
        (root / "public.cnf").write_text(
            "asn1=SEQUENCE:spki\n[spki]\nalgorithm=SEQUENCE:algorithm\n"
            "key=BITWRAP,SEQUENCE:public\n[algorithm]\noid=OID:rsaEncryption\n"
            "parameters=NULL\n[public]\n"
            f"modulus=INTEGER:0x{n}\nexponent=INTEGER:0x{e}\n"
        )
        (root / "signature").write_bytes(signature)
        for args in (
            ["asn1parse", "-genconf", "public.cnf", "-noout", "-out", "public.der"],
            [
                "pkey",
                "-pubin",
                "-inform",
                "DER",
                "-in",
                "public.der",
                "-out",
                "public.pem",
            ],
            ["dgst", "-sha256", "-verify", "public.pem", "-signature", "signature"],
        ):
            checked = subprocess.run(
                [openssl, *args],
                input=signed,
                check=False,
                cwd=root,
                capture_output=True,
                timeout=10,
            )
            if checked.returncode:
                raise Failure("denied")


def _identity(token, client, nonce):
    header, payload, signature = token.split(".")
    meta = json.loads(_decode(header))
    if meta["alg"] != "RS256":
        raise Failure("denied")
    keys = read_json(AUTH, "/.well-known/jwks.json")["keys"]
    key = next((k for k in keys if k["kid"] == meta["kid"] and k["kty"] == "RSA"), None)
    if not key:
        raise Failure("denied")
    _verify_signature(key, f"{header}.{payload}".encode("ascii"), _decode(signature))
    claims = json.loads(_decode(payload))
    if (
        claims["iss"] != "https://" + AUTH
        # OIDC permits either form. Trust only this registration, never extra audiences.
        or claims["aud"] not in (client, [client])
        or claims.get("azp", client) != client
        or claims["exp"] <= time.time()
        or claims["nonce"] != nonce
        or not claims["sub"]
    ):
        raise Failure("denied")
    return claims["sub"]


def _authorize(client, host_id, verifier, nonce):
    state = secrets.token_urlsafe(32)
    result = {}

    class Callback(BaseHTTPRequestHandler):
        def setup(self):
            self.request.settimeout(4)
            super().setup()

        def log_message(self, *args):
            pass  # The callback URL contains a one-use code.

        def do_GET(self):
            url = urlsplit(self.path)
            query = parse_qs(url.query)
            if url.path != "/auth/callback" or query.get("state") != [state]:
                self.send_error(400)
                return
            result.update({k: v[0] for k, v in query.items()})
            self.send_response(200)
            self.send_header("Content-Type", "text/plain")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(b"Return to Mobile Optimizer to check the connection.")

    with HTTPServer(("127.0.0.1", 0), Callback) as server:
        redirect = f"http://127.0.0.1:{server.server_port}/auth/callback"
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest())
        params = {
            "client_id": client,
            "ext_agent_host_id": host_id,
            "response_type": "code",
            "scope": f"openid profile email offline_access resource.invoke {PERMISSION}",
            "redirect_uri": redirect,
            "resource": RESOURCE,
            "state": state,
            "nonce": nonce,
            "code_challenge_method": "S256",
            "code_challenge": challenge.decode().rstrip("="),
        }
        if client == DYNAMIC:
            params["agent_name_hint"] = "Mobile Optimizer"
        if not webbrowser.open(
            f"https://{AUTH}/api/accounts/authorize?" + urlencode(params)
        ):
            raise Failure("prerequisite")
        server.timeout = 1
        deadline = time.monotonic() + 150
        while not result and time.monotonic() < deadline:
            server.handle_request()
    if not result:
        raise Failure("cancelled")
    if "error" in result or not result.get("code"):
        raise Failure("denied")
    issued = result.get("client_id", client)
    if issued == DYNAMIC or (client != DYNAMIC and client != issued):
        raise Failure("denied")
    return {"client_id": issued, "code": result["code"], "redirect_uri": redirect}


def _exchange(fields):
    tokens = read_json(
        AUTH,
        "/api/accounts/oauth/token",
        headers={"Content-Type": "application/x-www-form-urlencoded"},
        body=urlencode({**fields, "resource": RESOURCE}).encode(),
    )
    if PERMISSION not in tokens.get("scope", "").split() or not tokens.get(
        "access_token"
    ):
        raise Failure("denied")
    tokens["expires_at"] = time.time() + int(tokens["expires_in"])
    return tokens


def connect():
    if not shutil.which("openssl"):
        raise Failure("prerequisite")
    host = _read("host.json")
    if not host:
        host = {"id": uuid.uuid4().urn}
        _write("host.json", host)
    previous = _read("session.json")
    verifier, nonce = secrets.token_urlsafe(48), secrets.token_urlsafe(32)
    fields = _authorize(previous.get("client_id", DYNAMIC), host["id"], verifier, nonce)
    tokens = _exchange(
        {**fields, "grant_type": "authorization_code", "code_verifier": verifier}
    )
    try:
        subject = _identity(tokens["id_token"], fields["client_id"], nonce)
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise Failure("denied") from exc
    if previous and previous["subject"] != subject:
        raise Failure("denied")
    _write(
        "session.json", {**tokens, "client_id": fields["client_id"], "subject": subject}
    )


def session_available():
    """Check local readiness only. A request may still require reauthorization."""
    session = _read("session.json")
    return bool(
        session.get("access_token")
        and session.get("client_id")
        and session.get("subject")
        and PERMISSION in session.get("scope", "").split()
        and (session["expires_at"] > time.time() + 90 or session.get("refresh_token"))
    )


def access_token():
    session = _read("session.json")
    if PERMISSION not in session.get("scope", "").split():
        raise Failure("credentials")
    if session["expires_at"] <= time.time() + 90:
        if not session.get("refresh_token"):
            raise Failure("credentials")
        updated = _exchange(
            {
                "grant_type": "refresh_token",
                "client_id": session["client_id"],
                "refresh_token": session["refresh_token"],
            }
        )
        session.update(updated)
        _write("session.json", session)
    return session["access_token"]
