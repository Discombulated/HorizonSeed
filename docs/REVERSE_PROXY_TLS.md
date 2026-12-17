# Reverse proxy, TLS, and auth — deployment runbook

The HorizonSeed demo server speaks plain HTTP and has one shared API key
(`HS_API_KEY`). That is deliberate and bounded: **never expose it directly
beyond localhost.** Beyond localhost it goes behind a TLS-terminating
reverse proxy that you operate, with the app port bound to loopback (or a
private container network) only.

Honesty boundary unchanged: this hardens the *plumbing*. The analysis is
an offline deterministic sentence selector + heuristic pairing, not
validated, and candidate pairs are proposals for analyst review, not
findings. Model-call cap 180/200 used, 20 attempts remain (owner brief,
2026-12-17); this service makes no model calls by default and authorises
none. Fresh validation 10/14 thresholds, pairing recall 40% (16/40) —
see `docs/PRODUCTION_READINESS.md`. Docker build unverified locally (no
Docker binary on the dev machine, 2026-12-17) until `engine-ci` runs green.

## Topology

```
client ──HTTPS──> reverse proxy (TLS, HSTS, body/rate limits)
                     │  plain HTTP, loopback / private network only
                     └──> horizonseed-engine 127.0.0.1:8000
                            HS_API_KEY set (required non-loopback)
                            HS_MODEL_ENABLED=0 (default)
```

Rules that are not optional:

1. `HS_API_KEY` set to a CSPRNG value (`openssl rand -hex 32`), injected
   via environment/secret manager, never committed, never in a URL.
   The server refuses a non-loopback bind without it (fail closed);
   `HS_ALLOW_UNAUTHENTICATED=1` exists only for the case where the proxy
   or container port mapping already restricts access to localhost —
   prefer setting the key anyway.
2. App port reachable only from the proxy host/network. Compose already
   publishes `127.0.0.1:8000:8000`; keep it that way.
3. TLS at the proxy with a real certificate (ACME/Let's Encrypt or your
   CA). The app sends no HSTS header; the proxy must send
   `Strict-Transport-Security`. Without TLS the API key and document
   contents cross the network in clear.
4. Proxy enforces its own body-size, timeout, and per-client rate limits
   (defence in depth; app defaults: 10 MiB body, 30 req/min/IP,
   4 concurrent analyses, 64 connections).
5. `X-Forwarded-For` is **not trusted** by the app (spoofable), so behind
   a proxy every client shares the proxy's per-IP rate-limit bucket in
   the app. Per-client limiting must happen at the proxy (examples
   below). Do not "fix" this by trusting forwarded headers in the app
   without a trusted-proxy allowlist design.
6. `/health` and `/ready` are unauthenticated and minimal (no document
   data, no key, model status only). Either expose them for your
   orchestrator/uptime checks or restrict them at the proxy to your
   monitoring network — decide explicitly; `/` (UI) and `/analyse`
   are the user surface, and `/analyse` requires the key when set.
   Note the UI itself is unauthenticated HTML; the key is entered in
   the page and kept in page memory only. If the UI must not be public,
   restrict `/` at the proxy too (basic auth / IP allowlist / SSO in
   front), because a public UI plus a leaked key is full access.
7. One shared key = one trust level. There are no per-user accounts,
   scopes, or audit identities. Anyone with the key is fully trusted to
   submit documents. If you need per-user identity, put an authenticating
   proxy (OIDC/basic-auth with per-user credentials) in front and treat
   `HS_API_KEY` as the proxy-to-app credential only.
8. Logs: app emits structured JSON on stderr (route templates and
   exception types only; never document text or keys; client IPs are
   logged). Proxy access logs will contain client IPs and paths — set
   retention accordingly, and never log `Authorization` headers or
   request bodies at the proxy.

## nginx example

```nginx
# /etc/nginx/sites-available/horizonseed
limit_req_zone $binary_remote_addr zone=hs_analyse:10m rate=30r/m;

server {
    listen 443 ssl http2;
    server_name horizonseed.example.com;   # your hostname

    ssl_certificate     /etc/letsencrypt/live/horizonseed.example.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/horizonseed.example.com/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    add_header Strict-Transport-Security "max-age=31536000; includeSubDomains" always;

    client_max_body_size 10m;        # match HS_MAX_BODY_BYTES
    proxy_connect_timeout 5s;
    proxy_send_timeout 180s;         # > 120s whole-request PDF budget
    proxy_read_timeout 180s;

    location /analyse {
        limit_req zone=hs_analyse burst=10 nodelay;
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        # Authorization is forwarded as-is; the app checks HS_API_KEY.
        # Never log it: keep the default access_log format (no headers).
    }

    location / {
        proxy_pass http://127.0.0.1:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }

    # Optional: keep health/readiness internal-only.
    location = /health { allow 127.0.0.1; deny all;
                         proxy_pass http://127.0.0.1:8000; }
    location = /ready  { allow 127.0.0.1; deny all;
                         proxy_pass http://127.0.0.1:8000; }
}

server {  # HTTP -> HTTPS redirect only
    listen 80;
    server_name horizonseed.example.com;
    return 301 https://$host$request_uri;
}
```

## Caddy example

```caddyfile
horizonseed.example.com {
    encode gzip
    request_body {
        max_size 10MB
    }
    header Strict-Transport-Security "max-age=31536000; includeSubDomains"
    reverse_proxy 127.0.0.1:8000 {
        transport http {
            dial_timeout 5s
            response_header_timeout 180s
        }
    }
    # Per-client rate limiting needs the caddy-ratelimit plugin or an
    # upstream WAF; without it, the app's shared-bucket limit is the brake.
    log {
        output file /var/log/caddy/horizonseed.log
        # Do not enable header/body logging: Authorization must not land
        # in logs.
    }
}
```

Caddy obtains/renews certificates automatically for a public hostname.

## Key rotation and incident steps

- Rotate `HS_API_KEY`: generate a new key, restart the service with it,
  update clients/proxy. There is no overlap window (single key), so
  coordinate the cutover; a leaked key is revoked only by this restart.
- Suspected document-data exposure: documents are analysed in memory and
  not stored by the engine (PDF temp file deleted after extraction), so
  check proxy logs, host access, and who held the key; the app itself
  has no document store to breach. Say exactly that, no more.
- Disable PDF input quickly: there is no config flag today; remove
  `pdftotext` from the image/host (PDF submissions then get
  `503 pdf_unavailable`, text still works) or block `pdf_base64` at the
  proxy/WAF. A poppler CVE is the trigger to do this until patched.
- Take offline: stop the container/service; the proxy returns 502.
  `stop_grace_period` is 150s in compose so in-flight PDF work can finish.

## Pre-exposure checklist

- [ ] `HS_API_KEY` set (≥16 chars, CSPRNG), not in git, not in a URL.
- [ ] App bound to loopback/private only; firewall confirms 8000 is not
      reachable externally.
- [ ] TLS valid, HSTS present, HTTP redirects to HTTPS.
- [ ] Proxy body/rate/timeout limits set; `/health`+`/ready` exposure decided.
- [ ] `curl https://…/ready` shows `auth_configured: true`,
      `model.enabled: false` (unless a separate owner decision enabled
      the local-model client — `/analyse` stays offline regardless).
- [ ] Unauthenticated `POST /analyse` returns 401 through the proxy.
- [ ] Logs flowing, alert on 5xx + `startup_warning`; no Authorization
      headers or bodies in proxy logs.
- [ ] Limitations banner visible in UI before anyone submits a document.
