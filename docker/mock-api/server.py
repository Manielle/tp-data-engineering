"""
API "CRM" simulée pour le TP de collecte (bibliothèque standard uniquement).

Comportements volontairement réalistes :
  * OAuth2 client_credentials :  POST /oauth/token  (client_id / client_secret)
      -> jeton Bearer valable 300 s
  * Pagination :                 GET /customers?page=1&page_size=500
  * Limitation de débit :        ~10 % de réponses 429 avec en-tête Retry-After
  * Pannes transitoires :        ~3 % de réponses 500
  * Données "sales" :            emails manquants/invalides, doublons, pays mal saisis,
                                 dates de naissance dans le futur...
  * Incrémental :                GET /customers?updated_since=2026-03-01T00:00:00

Variables d'environnement : MOCK_CUSTOMERS (20000), MOCK_ERROR_RATE (0.03), MOCK_RATE_LIMIT (0.10)
"""
from __future__ import annotations

import json
import os
import random
import secrets
import time
from datetime import date, datetime, timedelta
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

N_CUSTOMERS = int(os.getenv("MOCK_CUSTOMERS", "20000"))
ERROR_RATE = float(os.getenv("MOCK_ERROR_RATE", "0.03"))
RATE_LIMIT = float(os.getenv("MOCK_RATE_LIMIT", "0.10"))
CLIENTS = {"shopflow": "s3cr3t-en-variable"}
TOKENS: dict[str, float] = {}

FIRST = ["Camille", "Lucas", "Léa", "Hugo", "Chloé", "Louis", "Emma", "Nathan", "Inès", "Jules",
         "Sarah", "Adam", "Manon", "Yanis", "Lina", "Gabriel", "Jade", "Raphaël", "Zoé", "Arthur"]
LAST = ["Martin", "Bernard", "Dubois", "Thomas", "Robert", "Richard", "Petit", "Durand", "Leroy",
        "Moreau", "Simon", "Laurent", "Lefebvre", "Michel", "Garcia", "David", "Bertrand", "Roux"]
COUNTRIES = ["FR", "FR", "FR", "FR", "BE", "CH", "DE", "ES", "IT", "LU"]
CITIES = {"FR": ["Paris", "Lyon", "Marseille", "Lille", "Nantes", "Bordeaux"], "BE": ["Bruxelles", "Liège"],
          "CH": ["Genève", "Lausanne"], "DE": ["Berlin", "Munich"], "ES": ["Madrid", "Barcelone"],
          "IT": ["Milan", "Rome"], "LU": ["Luxembourg"]}


def make_customer(i: int) -> dict:
    """Client déterministe (même id -> mêmes données) avec ~5 % d'anomalies."""
    r = random.Random(i)
    country = r.choice(COUNTRIES)
    first, last = r.choice(FIRST), r.choice(LAST)
    email = f"{first}.{last}{i}@example.com".lower().replace("é", "e").replace("ë", "e").replace("è", "e")
    birth = date(1950, 1, 1) + timedelta(days=r.randint(0, 365 * 55))
    signup = datetime(2023, 1, 1) + timedelta(minutes=r.randint(0, 60 * 24 * 1000))
    updated = datetime(2026, 1, 1) + timedelta(minutes=(i * 7919) % (60 * 24 * 300))
    c = {
        "customer_id": f"C{i:06d}",
        "first_name": first,
        "last_name": last,
        "email": email,
        "phone": f"+33 6 {r.randint(10, 99)} {r.randint(10, 99)} {r.randint(10, 99)} {r.randint(10, 99)}",
        "birth_date": birth.isoformat(),
        "country": country,
        "city": r.choice(CITIES[country]),
        "signup_date": signup.isoformat(timespec="seconds"),
        "consent_marketing": r.random() < 0.6,
        "updated_at": updated.isoformat(timespec="seconds"),
    }
    # --- anomalies volontaires ---
    roll = r.random()
    if roll < 0.010:
        c["email"] = None
    elif roll < 0.020:
        c["email"] = c["email"].replace("@", "_at_")          # email invalide
    elif roll < 0.025:
        c["country"] = country.lower() + " "                     # saisie sale
    elif roll < 0.030:
        c["birth_date"] = "2031-02-30"                           # date impossible
    elif roll < 0.035:
        c["birth_date"] = (date.today() + timedelta(days=400)).isoformat()  # futur
    return c


def all_customers() -> list[dict]:
    rows = [make_customer(i) for i in range(1, N_CUSTOMERS + 1)]
    # ~0,5 % de doublons exacts (même customer_id renvoyé deux fois)
    rows += [make_customer(i) for i in range(1, N_CUSTOMERS + 1, 200)]
    rows.sort(key=lambda c: c["customer_id"])
    return rows


CUSTOMERS = all_customers()


class Handler(BaseHTTPRequestHandler):
    server_version = "ShopFlowCRM/1.0"

    # ------------------------------------------------------------------ utils
    def _send(self, status: int, payload: dict, headers: dict | None = None) -> None:
        body = json.dumps(payload, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.end_headers()
        self.wfile.write(body)

    def _authorized(self) -> bool:
        auth = self.headers.get("Authorization", "")
        if not auth.startswith("Bearer "):
            return False
        exp = TOKENS.get(auth[7:])
        return exp is not None and exp > time.time()

    # ------------------------------------------------------------------ routes
    def do_POST(self):  # noqa: N802
        if urlparse(self.path).path != "/oauth/token":
            return self._send(404, {"error": "not_found"})
        length = int(self.headers.get("Content-Length", 0))
        raw = self.rfile.read(length).decode()
        if "json" in self.headers.get("Content-Type", ""):
            form = json.loads(raw or "{}")
        else:
            form = {k: v[0] for k, v in parse_qs(raw).items()}
        if form.get("grant_type") != "client_credentials":
            return self._send(400, {"error": "unsupported_grant_type"})
        if CLIENTS.get(form.get("client_id")) != form.get("client_secret"):
            return self._send(401, {"error": "invalid_client"})
        token = secrets.token_urlsafe(24)
        TOKENS[token] = time.time() + 300
        return self._send(200, {"access_token": token, "token_type": "Bearer", "expires_in": 300})

    def do_GET(self):  # noqa: N802
        url = urlparse(self.path)
        if url.path == "/health":
            return self._send(200, {"status": "ok", "customers": len(CUSTOMERS)})
        if url.path != "/customers":
            return self._send(404, {"error": "not_found"})
        if not self._authorized():
            return self._send(401, {"error": "invalid_token"}, {"WWW-Authenticate": "Bearer"})

        # Pannes simulées (AVANT tout traitement, comme un vrai load-balancer)
        roll = random.random()
        if roll < RATE_LIMIT:
            return self._send(429, {"error": "rate_limited"}, {"Retry-After": "1"})
        if roll < RATE_LIMIT + ERROR_RATE:
            return self._send(500, {"error": "internal_error"})

        q = parse_qs(url.query)
        page = max(1, int(q.get("page", ["1"])[0]))
        size = min(1000, max(1, int(q.get("page_size", ["500"])[0])))
        rows = CUSTOMERS
        if "updated_since" in q:
            since = q["updated_since"][0]
            rows = [c for c in rows if c["updated_at"] > since]
        total_pages = max(1, -(-len(rows) // size))
        chunk = rows[(page - 1) * size: page * size]
        time.sleep(0.05)  # latence réseau simulée
        nxt = f"/customers?page={page + 1}&page_size={size}" if page < total_pages else None
        return self._send(200, {"data": chunk, "page": page, "page_size": size,
                                "total_pages": total_pages, "total": len(rows), "next": nxt})

    def log_message(self, fmt, *args):  # logs compacts
        print(f"[mock-api] {self.address_string()} {fmt % args}", flush=True)


if __name__ == "__main__":
    print(f"[mock-api] {len(CUSTOMERS)} clients chargés — écoute sur :8000", flush=True)
    ThreadingHTTPServer(("0.0.0.0", 8000), Handler).serve_forever()
