import hashlib
import json
import secrets
import time
from datetime import datetime, timezone
from urllib.parse import urlparse

from workers import Response, WorkerEntrypoint

API_VERSION = "2023-compat-1"
_MEMORY = {}

ROUTES = [
    ("GET", "/health", "Health and build status"),
    ("GET", "/api", "API index and route catalog"),
    ("GET", "/api/v1/catalog", "Machine-readable route catalog"),
    ("POST", "/api/auth/register", "Create a revival account"),
    ("POST", "/api/auth/login", "Create a session"),
    ("GET", "/api/auth/me", "Read the current session user"),
    ("POST", "/api/auth/logout", "Revoke the current session"),
    ("GET", "/api/users/:id", "Read a user profile"),
    ("PATCH", "/api/users/:id", "Update the current user's profile"),
    ("GET", "/api/players/:id", "Read player presence/profile"),
    ("POST", "/api/players/presence", "Update player presence"),
    ("GET", "/api/rooms", "List public rooms"),
    ("POST", "/api/rooms", "Create a room"),
    ("GET", "/api/rooms/:id", "Read a room"),
    ("POST", "/api/matchmaking", "Find or create a matchmaking ticket"),
    ("GET", "/api/inventory", "Read current user's inventory"),
    ("POST", "/api/inventory/grant", "Grant a development item to current user"),
    ("GET", "/api/notifications", "Read current user's notifications"),
    ("POST", "/api/telemetry", "Accept client telemetry"),
]


def now_iso():
    return datetime.now(timezone.utc).isoformat()


def new_id(prefix="id"):
    return prefix + "_" + secrets.token_hex(10)


def json_response(data, status=200, origin="*"):
    return Response(
        json.dumps(data, separators=(",", ":")),
        status=status,
        headers={
            "content-type": "application/json; charset=utf-8",
            "cache-control": "no-store",
            "access-control-allow-origin": origin,
            "access-control-allow-methods": "GET,POST,PATCH,PUT,DELETE,OPTIONS",
            "access-control-allow-headers": "Content-Type,Authorization,X-Client-Version",
            "access-control-max-age": "86400",
            "vary": "Origin",
        },
    )


def html_response(origin="*"):
    page = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Spaghetti Rec Network</title>
<style>
:root{color-scheme:dark;font-family:system-ui;background:#10131b;color:#eef2ff}
body{margin:0}header{padding:42px 7vw;background:linear-gradient(120deg,#17243b,#27204a)}
main{max-width:1000px;margin:30px auto;padding:0 22px}.tag{color:#9fb5ff}
h1{margin:0 0 8px;font-size:clamp(30px,5vw,48px)}
.panel{background:#1a2030;border:1px solid #303a52;border-radius:14px;padding:20px;margin:16px 0}
code{color:#a9c1ff}a{color:#a9c1ff}.route{padding:9px 0;border-bottom:1px solid #303a52}
.method{display:inline-block;width:75px;font-weight:700;color:#9fe4c0}
small{color:#aab4cb}
</style></head><body>
<header><div class="tag">COMMUNITY REVIVAL • 2023 COMPATIBILITY</div>
<h1>Spaghetti Rec Network</h1><p>Cloudflare-hosted Python API service.</p></header>
<main><section class="panel"><h2>Server status</h2>
<p>Python Worker is running. Check <a href="/health">/health</a> for live status.</p>
<p><a href="/api">Open API index</a> · <a href="/api/v1/catalog">View route catalog</a></p>
</section><section class="panel"><h2>Available API routes</h2>
""" + "".join(
        '<div class="route"><span class="method">' + method + '</span><code>' + path +
        '</code><br><small>' + description + '</small></div>'
        for method, path, description in ROUTES
    ) + """</section><section class="panel"><h2>Persistent storage</h2>
<p>Bind a Cloudflare Workers KV namespace with the variable name
<code>DATA</code> to persist accounts, sessions, rooms, and inventory.</p>
</section><small>Independent community project. Not affiliated with Rec Room, Inc.</small>
</main></body></html>"""
    return Response(
        page,
        headers={
            "content-type": "text/html; charset=utf-8",
            "access-control-allow-origin": origin,
            "access-control-allow-methods": "GET,POST,PATCH,PUT,DELETE,OPTIONS",
            "access-control-allow-headers": "Content-Type,Authorization,X-Client-Version",
        },
    )


class Default(WorkerEntrypoint):
    async def store_get(self, key):
        if getattr(self.env, "DATA", None):
            raw = await self.env.DATA.get(key)
            if raw is None:
                return None
            try:
                return json.loads(raw)
            except (TypeError, ValueError):
                return raw
        return _MEMORY.get(key)

    async def store_put(self, key, value):
        encoded = json.dumps(value, separators=(",", ":"))
        if getattr(self.env, "DATA", None):
            await self.env.DATA.put(key, encoded)
        else:
            _MEMORY[key] = value

    async def store_delete(self, key):
        if getattr(self.env, "DATA", None):
            await self.env.DATA.delete(key)
        else:
            _MEMORY.pop(key, None)

    async def request_body(self, request):
        try:
            value = await request.json()
            return value if isinstance(value, dict) else {}
        except Exception:
            return {}

    def safe_user(self, user):
        if not user:
            return None
        return {key: value for key, value in user.items() if key != "passwordHash"}

    def bearer(self, request):
        value = request.headers.get("Authorization") or ""
        return value[7:] if value.startswith("Bearer ") else ""

    async def current_user(self, request):
        token = self.bearer(request)
        if not token:
            return None
        session = await self.store_get("session:" + token)
        if not session or session.get("expiresAt", 0) < int(time.time() * 1000):
            return None
        return await self.store_get("user:" + session.get("userId", ""))

    async def fetch(self, request):
        origin = request.headers.get("Origin") or "*"
        method = request.method.upper()
        path = urlparse(request.url).path.rstrip("/") or "/"

        if method == "OPTIONS":
            return json_response({}, 204, origin)
        if method == "GET" and path == "/":
            return html_response(origin)
        if method == "GET" and path in ("/health", "/api/health"):
            return json_response({
                "status": "ok",
                "service": "Spaghetti Rec 2023 Revival API",
                "version": API_VERSION,
                "storage": "cloudflare-kv" if getattr(self.env, "DATA", None) else "ephemeral-memory",
                "timestamp": now_iso(),
                "runtime": "python",
            }, origin=origin)
        if method == "GET" and path in ("/api", "/api/v1/catalog"):
            return json_response({
                "name": "Spaghetti Rec 2023 Revival API",
                "version": API_VERSION,
                "runtime": "python",
                "documentation": "/api/v1/catalog",
                "routes": [{"method": m, "path": p, "description": d} for m, p, d in ROUTES],
            }, origin=origin)

        data = await self.request_body(request)
        if method == "POST" and path == "/api/auth/register":
            username = str(data.get("username", "")).strip()
            password = str(data.get("password", ""))
            if not (3 <= len(username) <= 24 and username.replace("_", "").isalnum()) or len(password) < 8:
                return json_response({"error": "Use a 3–24 character username and a password of at least 8 characters."}, 400, origin)
            key = "username:" + username.lower()
            if await self.store_get(key):
                return json_response({"error": "Username already exists."}, 409, origin)
            user = {
                "id": new_id("user"),
                "username": username,
                "displayName": username,
                "createdAt": now_iso(),
                "presence": "offline",
                "passwordHash": hashlib.sha256(password.encode()).hexdigest(),
            }
            await self.store_put("user:" + user["id"], user)
            await self.store_put(key, user["id"])
            return json_response({"user": self.safe_user(user)}, 201, origin)

        if method == "POST" and path == "/api/auth/login":
            username = str(data.get("username", "")).strip()
            password = str(data.get("password", ""))
            user_id = await self.store_get("username:" + username.lower())
            user = await self.store_get("user:" + user_id) if user_id else None
            supplied = hashlib.sha256(password.encode()).hexdigest()
            if not user or user.get("passwordHash") != supplied:
                return json_response({"error": "Invalid username or password."}, 401, origin)
            token = new_id("session")
            await self.store_put("session:" + token, {
                "userId": user["id"],
                "expiresAt": int(time.time() * 1000) + 30 * 24 * 60 * 60 * 1000,
            })
            return json_response({
                "token": token, "tokenType": "Bearer", "expiresIn": 2592000,
                "user": self.safe_user(user),
            }, origin=origin)

        user = await self.current_user(request)
        if method == "GET" and path == "/api/auth/me":
            return json_response({"user": self.safe_user(user)} if user else {"error": "Authentication required."}, 200 if user else 401, origin)
        if method == "POST" and path == "/api/auth/logout":
            token = self.bearer(request)
            if token:
                await self.store_delete("session:" + token)
            return json_response({"success": True}, origin=origin)

        public_get = method == "GET" and (
            (path.startswith("/api/users/") and path.count("/") == 3)
            or (path.startswith("/api/players/") and path.count("/") == 3)
            or path == "/api/rooms"
        )
        if path.startswith("/api/") and path not in (
            "/api/auth/register", "/api/auth/login", "/api/auth/logout"
        ) and not user and not public_get:
            return json_response({"error": "Authentication required.", "code": "AUTH_REQUIRED"}, 401, origin)

        parts = path.split("/")
        if len(parts) == 4 and parts[1] == "api" and parts[2] == "users":
            target = await self.store_get("user:" + parts[3])
            if not target:
                return json_response({"error": "User not found."}, 404, origin)
            if method == "GET":
                return json_response({"user": self.safe_user(target)}, origin=origin)
            if method == "PATCH" and user and user["id"] == target["id"]:
                if isinstance(data.get("displayName"), str):
                    target["displayName"] = data["displayName"][:40]
                await self.store_put("user:" + target["id"], target)
                return json_response({"user": self.safe_user(target)}, origin=origin)

        if len(parts) == 4 and parts[1] == "api" and parts[2] == "players" and method == "GET":
            target = await self.store_get("user:" + parts[3])
            return json_response({"player": self.safe_user(target)} if target else {"error": "Player not found."}, 200 if target else 404, origin)

        if method == "POST" and path == "/api/players/presence" and user:
            user["presence"] = str(data.get("presence") or "online")[:24]
            user["lastSeenAt"] = now_iso()
            await self.store_put("user:" + user["id"], user)
            return json_response({"success": True, "presence": user["presence"]}, origin=origin)

        if path == "/api/rooms" and method == "GET":
            rooms = await self.store_get("rooms") or []
            return json_response({"rooms": [room for room in rooms if room.get("public") is not False]}, origin=origin)

        if path == "/api/rooms" and method == "POST" and user:
            rooms = await self.store_get("rooms") or []
            try:
                capacity = int(data.get("capacity", 12))
            except (TypeError, ValueError):
                capacity = 12
            room = {
                "id": new_id("room"),
                "name": str(data.get("name") or "New Room")[:80],
                "ownerId": user["id"],
                "public": data.get("public") is not False,
                "capacity": max(1, min(40, capacity)),
                "createdAt": now_iso(),
                "players": [user["id"]],
            }
            rooms.append(room)
            await self.store_put("rooms", rooms)
            return json_response({"room": room}, 201, origin)

        if len(parts) == 4 and parts[1:3] == ["api", "rooms"] and method == "GET":
            rooms = await self.store_get("rooms") or []
            room = next((item for item in rooms if item["id"] == parts[3]), None)
            return json_response({"room": room} if room else {"error": "Room not found."}, 200 if room else 404, origin)

        if method == "POST" and path == "/api/matchmaking" and user:
            rooms = await self.store_get("rooms") or []
            room = next((item for item in rooms if item.get("public") is not False and len(item.get("players", [])) < item.get("capacity", 12)), None)
            if room and user["id"] not in room["players"]:
                room["players"].append(user["id"])
                await self.store_put("rooms", rooms)
            return json_response({"ticketId": new_id("ticket"), "status": "matched" if room else "waiting", "room": room}, origin=origin)

        if path == "/api/inventory" and method == "GET" and user:
            return json_response({"items": await self.store_get("inventory:" + user["id"]) or []}, origin=origin)

        if path == "/api/inventory/grant" and method == "POST" and user:
            items = await self.store_get("inventory:" + user["id"]) or []
            try:
                quantity = int(data.get("quantity", 1))
            except (TypeError, ValueError):
                quantity = 1
            item = {
                "id": new_id("item"),
                "itemId": str(data.get("itemId") or "community-test-item")[:100],
                "quantity": max(1, min(999, quantity)),
                "grantedAt": now_iso(),
            }
            items.append(item)
            await self.store_put("inventory:" + user["id"], items)
            return json_response({"item": item}, 201, origin)

        if path == "/api/notifications" and method == "GET" and user:
            return json_response({"notifications": await self.store_get("notifications:" + user["id"]) or []}, origin=origin)

        if path == "/api/telemetry" and method == "POST":
            return json_response({"accepted": True, "eventId": new_id("event"), "receivedAt": now_iso()}, 202, origin)

        return json_response({
            "error": "Endpoint not implemented.",
            "code": "ENDPOINT_NOT_IMPLEMENTED",
            "method": method,
            "path": path,
            "version": API_VERSION,
            "hint": "Check /api/v1/catalog and add exact client routes from sanitized 2023 client logs.",
        }, 404, origin)
