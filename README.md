# Spaghetti Rec 2023 Revival API

Independent community revival backend starter for a 2023-era Rec Room client. Not affiliated with Rec Room, Inc.

## Deploy from Cloudflare dashboard — no Wrangler

1. Open **Cloudflare Dashboard → Workers & Pages → Create → Create Worker**.
2. Name it (for example, `spaghetti-rec-2023`) and deploy the starter.
3. Open **Edit code**, replace the editor contents with the complete contents of `worker.js`, then select **Deploy**.
4. Visit the Worker URL. The dashboard is at `/`, health check at `/health`, API index at `/api`.

No build step, package install, Wrangler CLI, or `wrangler deploy` is needed.

## Persistent storage

The Worker runs without bindings, but its fallback memory is temporary and may disappear between requests or isolate restarts. For persistent accounts, sessions, rooms, and inventory:

1. Create a **Workers KV** namespace in Cloudflare.
2. Open the Worker → **Settings → Bindings → Add → KV Namespace**.
3. Set the variable name to exactly `DATA` and select the namespace.
4. Save and deploy.

## Included routes

- `GET /health`, `GET /api`, `GET /api/v1/catalog`
- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout`
- `GET /api/users/:id`, `PATCH /api/users/:id`
- `GET /api/players/:id`, `POST /api/players/presence`
- `GET /api/rooms`, `POST /api/rooms`, `GET /api/rooms/:id`
- `POST /api/matchmaking`
- `GET /api/inventory`, `POST /api/inventory/grant`
- `GET /api/notifications`, `POST /api/telemetry`

Authenticated endpoints use `Authorization: Bearer <token>`. These are revival-only accounts; never send Rec Room production passwords or reuse account credentials.

## Compatibility status and next steps

This is a working API foundation, not a claim that every proprietary Rec Room 2023 endpoint or protocol has been reproduced. The client may use additional paths, payload formats, headers, authentication, realtime transports, or binary protocols. Unknown paths return structured `ENDPOINT_NOT_IMPLEMENTED` JSON. Add exact compatibility routes using sanitized client logs and observed request/response schemas.

Cloudflare KV is eventually consistent and unsuitable for strongly consistent matchmaking or realtime presence at scale. A public production service should add Durable Objects for room state, matchmaking, and WebSocket coordination, plus rate limiting and a password hashing scheme designed for production before launch.
