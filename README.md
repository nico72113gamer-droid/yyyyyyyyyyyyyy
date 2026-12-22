# Spaghetti Rec 2023 Revival API (Python)

This project uses a **Python Cloudflare Worker**. The API implementation is in `worker.py`; there is no JavaScript worker source file.

## Deploy to Cloudflare

Cloudflare Python Workers are deployed with PyWrangler. They are not deployed by pasting Python into the normal JavaScript Worker editor.

1. Install [uv](https://docs.astral.sh/uv/) and Node.js on your computer.
2. Download or clone this repository.
3. In the repository folder, run `uv sync`.
4. Run `uv run pywrangler deploy`.
5. Follow the login/deployment prompts. Your Worker URL will be shown after deployment.

For local testing, run `uv run pywrangler dev`.

## Persistent storage

The Worker runs without a binding, but fallback memory is temporary. For persistent accounts, sessions, rooms, and inventory:

1. Create a Workers KV namespace in Cloudflare.
2. Open the Worker in Cloudflare Dashboard → **Settings → Bindings**.
3. Add a **KV namespace** binding with variable name exactly `DATA`.
4. Select the namespace and save.

## Included routes

- `GET /health`, `GET /api`, `GET /api/v1/catalog`
- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout`
- `GET /api/users/:id`, `PATCH /api/users/:id`
- `GET /api/players/:id`, `POST /api/players/presence`
- `GET /api/rooms`, `POST /api/rooms`, `GET /api/rooms/:id`
- `POST /api/matchmaking`
- `GET /api/inventory`, `POST /api/inventory/grant`
- `GET /api/notifications`, `POST /api/telemetry`

Authenticated routes use `Authorization: Bearer <token>`. These are revival-only accounts. Do not send Rec Room production passwords or reuse account credentials.

## Compatibility status

This is a working API foundation, not a claim that every proprietary Rec Room 2023 endpoint or protocol has been recreated. The 2023 client may use additional paths, payload formats, headers, authentication, realtime transports, or binary protocols. Unknown paths return structured `ENDPOINT_NOT_IMPLEMENTED` JSON. Add exact compatibility routes using sanitized client logs and observed request/response schemas.

For production, use a purpose-built password hashing scheme, rate limiting, Durable Objects for strongly consistent matchmaking/realtime state, and review all authentication and data-handling behavior before public launch.

## Cloudflare references

- [Python Workers](https://developers.cloudflare.com/workers/languages/python/)
- [How Python Workers work](https://developers.cloudflare.com/workers/languages/python/how-python-workers-work/)
