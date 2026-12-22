/**
 * Spaghetti Rec 2023 Revival API
 * Cloudflare Workers module worker. No Wrangler CLI required.
 *
 * Optional binding: KV namespace named DATA for persistent storage.
 */
const memory = new Map();
const API_VERSION = "2023-compat-1";
const ROUTES = [
  ["GET", "/health", "Health and build status"],
  ["GET", "/api", "API index and route catalog"],
  ["GET", "/api/v1/catalog", "Machine-readable route catalog"],
  ["POST", "/api/auth/register", "Create a revival account"],
  ["POST", "/api/auth/login", "Create a session"],
  ["GET", "/api/auth/me", "Read the current session user"],
  ["POST", "/api/auth/logout", "Revoke the current session"],
  ["GET", "/api/users/:id", "Read a user profile"],
  ["PATCH", "/api/users/:id", "Update the current user's profile"],
  ["GET", "/api/players/:id", "Read player presence/profile"],
  ["POST", "/api/players/presence", "Update player presence"],
  ["GET", "/api/rooms", "List public rooms"],
  ["POST", "/api/rooms", "Create a room"],
  ["GET", "/api/rooms/:id", "Read a room"],
  ["POST", "/api/matchmaking", "Find or create a matchmaking ticket"],
  ["GET", "/api/inventory", "Read current user's inventory"],
  ["POST", "/api/inventory/grant", "Grant a development item to current user"],
  ["GET", "/api/notifications", "Read current user's notifications"],
  ["POST", "/api/telemetry", "Accept client telemetry"]
];

const json = (data, status = 200, headers = {}) =>
  new Response(JSON.stringify(data), { status, headers: { "content-type": "application/json; charset=utf-8", "cache-control": "no-store", ...headers } });

function cors(request, response) {
  const origin = request.headers.get("Origin") || "*";
  const h = new Headers(response.headers);
  h.set("access-control-allow-origin", origin);
  h.set("vary", "Origin");
  h.set("access-control-allow-methods", "GET,POST,PATCH,PUT,DELETE,OPTIONS");
  h.set("access-control-allow-headers", "Content-Type,Authorization,X-Client-Version");
  h.set("access-control-max-age", "86400");
  return new Response(response.body, { status: response.status, headers: h });
}
async function readStore(env, key) {
  if (env.DATA) return await env.DATA.get(key, "json");
  return memory.get(key) ?? null;
}
async function writeStore(env, key, value) {
  if (env.DATA) return await env.DATA.put(key, JSON.stringify(value));
  memory.set(key, value);
}
async function removeStore(env, key) {
  if (env.DATA) return await env.DATA.delete(key);
  memory.delete(key);
}
async function body(request) {
  try { return await request.json(); } catch { return {}; }
}
function id(prefix = "id") {
  return prefix + "_" + crypto.randomUUID().replaceAll("-", "").slice(0, 20);
}
async function digest(value) {
  const bytes = await crypto.subtle.digest("SHA-256", new TextEncoder().encode(value));
  return [...new Uint8Array(bytes)].map(x => x.toString(16).padStart(2, "0")).join("");
}
function bearer(request) {
  const value = request.headers.get("Authorization") || "";
  return value.startsWith("Bearer ") ? value.slice(7) : "";
}
async function currentUser(request, env) {
  const token = bearer(request);
  if (!token) return null;
  const session = await readStore(env, "session:" + token);
  if (!session || session.expiresAt < Date.now()) return null;
  return await readStore(env, "user:" + session.userId);
}
function safeUser(user) {
  if (!user) return null;
  const { passwordHash, ...publicUser } = user;
  return publicUser;
}
function html() {
  return `<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Spaghetti Rec 2023 API</title><style>
  :root{color-scheme:dark;font-family:system-ui;background:#10131b;color:#eef2ff}body{margin:0}header{padding:42px 7vw;background:linear-gradient(120deg,#17243b,#27204a)}main{max-width:1000px;margin:30px auto;padding:0 22px}.tag{color:#9fb5ff}h1{margin:0 0 8px;font-size:clamp(30px,5vw,48px)}.panel{background:#1a2030;border:1px solid #303a52;border-radius:14px;padding:20px;margin:16px 0}code{color:#a9c1ff}a{color:#a9c1ff}.route{display:grid;grid-template-columns:75px 1fr;gap:12px;padding:9px 0;border-bottom:1px solid #303a52}.method{font-weight:700;color:#9fe4c0}small{color:#aab4cb}
  </style></head><body><header><div class="tag">COMMUNITY REVIVAL • 2023 COMPATIBILITY</div><h1>Spaghetti Rec Network</h1><p>Cloudflare-hosted API service and compatibility dashboard.</p></header><main><section class="panel"><h2>Server status</h2><p id="status">Checking API…</p><p><a href="/api">Open API index</a> · <a href="/api/v1/catalog">View route catalog</a></p></section><section class="panel"><h2>Available API routes</h2><div id="routes">Loading…</div></section><section class="panel"><h2>Deployment note</h2><p>Deploy this Worker from the Cloudflare dashboard. For persistent accounts, sessions, rooms and inventory, create a Workers KV namespace and bind it as <code>DATA</code>.</p></section><small>Independent community project. Not affiliated with or endorsed by Rec Room, Inc.</small></main><script>
  Promise.all([fetch('/health').then(r=>r.json()),fetch('/api/v1/catalog').then(r=>r.json())]).then(([s,c])=>{document.querySelector('#status').textContent=s.status+' · '+s.version+' · storage: '+s.storage;document.querySelector('#routes').innerHTML=c.routes.map(x=>'<div class="route"><span class="method">'+x.method+'</span><span><code>'+x.path+'</code><br><small>'+x.description+'</small></span></div>').join('')}).catch(()=>document.querySelector('#status').textContent='API status unavailable');
  </script></body></html>`;
}

async function handle(request, env) {
  const url = new URL(request.url), path = url.pathname.replace(/\/$/, "") || "/", method = request.method.toUpperCase();
  if (method === "OPTIONS") return new Response(null, { status: 204 });
  if (method === "GET" && path === "/") return new Response(html(), { headers: { "content-type": "text/html; charset=utf-8" } });
  if (method === "GET" && (path === "/health" || path === "/api/health"))
    return json({ status: "ok", service: "Spaghetti Rec 2023 Revival API", version: API_VERSION, storage: env.DATA ? "cloudflare-kv" : "ephemeral-memory", timestamp: new Date().toISOString() });
  if (method === "GET" && (path === "/api" || path === "/api/v1/catalog"))
    return json({ name: "Spaghetti Rec 2023 Revival API", version: API_VERSION, documentation: "/api/v1/catalog", routes: ROUTES });

  const data = await body(request);
  if (method === "POST" && path === "/api/auth/register") {
    const username = String(data.username || "").trim();
    const password = String(data.password || "");
    if (!/^[A-Za-z0-9_]{3,24}$/.test(username) || password.length < 8)
      return json({ error: "Use a 3–24 character username and a password of at least 8 characters." }, 400);
    const key = "username:" + username.toLowerCase();
    if (await readStore(env, key)) return json({ error: "Username already exists." }, 409);
    const user = { id: id("user"), username, displayName: username, createdAt: new Date().toISOString(), presence: "offline" };
    user.passwordHash = await digest(password);
    await writeStore(env, "user:" + user.id, user); await writeStore(env, key, user.id);
    return json({ user: safeUser(user) }, 201);
  }
  if (method === "POST" && path === "/api/auth/login") {
    const username = String(data.username || "").trim(), password = String(data.password || "");
    const userId = await readStore(env, "username:" + username.toLowerCase());
    const user = userId && await readStore(env, "user:" + userId);
    if (!user || user.passwordHash !== await digest(password)) return json({ error: "Invalid username or password." }, 401);
    const token = id("session");
    await writeStore(env, "session:" + token, { userId: user.id, expiresAt: Date.now() + 30 * 24 * 60 * 60 * 1000 });
    return json({ token, tokenType: "Bearer", expiresIn: 2592000, user: safeUser(user) });
  }
  const user = await currentUser(request, env);
  if (method === "GET" && path === "/api/auth/me")
    return user ? json({ user: safeUser(user) }) : json({ error: "Authentication required." }, 401);
  if (method === "POST" && path === "/api/auth/logout") {
    const token = bearer(request); if (token) await removeStore(env, "session:" + token);
    return json({ success: true });
  }
  const publicGet = method === "GET" && (/^\\/api\\/(users|players)\\/[^/]+$/.test(path) || path === "/api/rooms");
  if (path.startsWith("/api/") && !["/api/auth/register", "/api/auth/login", "/api/auth/logout"].includes(path) && !user && !publicGet)
    return json({ error: "Authentication required.", code: "AUTH_REQUIRED" }, 401);

  let match;
  if ((match = path.match(/^\/api\/users\/([^/]+)$/))) {
    const target = await readStore(env, "user:" + match[1]);
    if (!target) return json({ error: "User not found." }, 404);
    if (method === "GET") return json({ user: safeUser(target) });
    if (method === "PATCH" && user && user.id === target.id) {
      if (typeof data.displayName === "string") target.displayName = data.displayName.slice(0, 40);
      await writeStore(env, "user:" + target.id, target); return json({ user: safeUser(target) });
    }
  }
  if ((match = path.match(/^\/api\/players\/([^/]+)$/)) && method === "GET") {
    const target = await readStore(env, "user:" + match[1]);
    return target ? json({ player: safeUser(target) }) : json({ error: "Player not found." }, 404);
  }
  if (method === "POST" && path === "/api/players/presence" && user) {
    user.presence = String(data.presence || "online").slice(0, 24);
    user.lastSeenAt = new Date().toISOString(); await writeStore(env, "user:" + user.id, user);
    return json({ success: true, presence: user.presence });
  }
  if (path === "/api/rooms" && method === "GET") {
    const rooms = await readStore(env, "rooms") || [];
    return json({ rooms: rooms.filter(r => r.public !== false) });
  }
  if (path === "/api/rooms" && method === "POST" && user) {
    const rooms = await readStore(env, "rooms") || [];
    const room = { id: id("room"), name: String(data.name || "New Room").slice(0, 80), ownerId: user.id, public: data.public !== false, capacity: Math.min(40, Math.max(1, Number(data.capacity) || 12)), createdAt: new Date().toISOString(), players: [user.id] };
    rooms.push(room); await writeStore(env, "rooms", rooms); return json({ room }, 201);
  }
  if ((match = path.match(/^\/api\/rooms\/([^/]+)$/)) && method === "GET") {
    const rooms = await readStore(env, "rooms") || [], room = rooms.find(r => r.id === match[1]);
    return room ? json({ room }) : json({ error: "Room not found." }, 404);
  }
  if (method === "POST" && path === "/api/matchmaking" && user) {
    const rooms = await readStore(env, "rooms") || [];
    const room = rooms.find(r => r.public !== false && r.players.length < r.capacity);
    if (room && !room.players.includes(user.id)) { room.players.push(user.id); await writeStore(env, "rooms", rooms); }
    return json({ ticketId: id("ticket"), status: room ? "matched" : "waiting", room: room || null });
  }
  if (path === "/api/inventory" && method === "GET" && user)
    return json({ items: await readStore(env, "inventory:" + user.id) || [] });
  if (path === "/api/inventory/grant" && method === "POST" && user) {
    const items = await readStore(env, "inventory:" + user.id) || [];
    const item = { id: id("item"), itemId: String(data.itemId || "community-test-item").slice(0, 100), quantity: Math.max(1, Math.min(999, Number(data.quantity) || 1)), grantedAt: new Date().toISOString() };
    items.push(item); await writeStore(env, "inventory:" + user.id, items); return json({ item }, 201);
  }
  if (path === "/api/notifications" && method === "GET" && user)
    return json({ notifications: await readStore(env, "notifications:" + user.id) || [] });
  if (path === "/api/telemetry" && method === "POST")
    return json({ accepted: true, eventId: id("event"), receivedAt: new Date().toISOString() }, 202);

  return json({ error: "Endpoint not implemented.", code: "ENDPOINT_NOT_IMPLEMENTED", method, path, version: API_VERSION, hint: "Check /api/v1/catalog. Add the exact client endpoint and request schema as it is identified from 2023 client logs." }, 404);
}

export default {
  async fetch(request, env) {
    try { return cors(request, await handle(request, env)); }
    catch (error) { return cors(request, json({ error: "Internal server error.", detail: "Check Worker logs in Cloudflare." }, 500)); }
  }
};
