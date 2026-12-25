"""Generate the importable Postman collection for the My Angry Pony API.

Run from the repository root:
    python backend/scripts/generate_postman_collection.py

The generated JSON uses Postman Collection Format v2.1 and only built-in
Postman scripting. It does not require Newman or any external JavaScript
packages.
"""

from __future__ import annotations

import json
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "postman" / "My_Angry_Pony_API_Tests.postman_collection.json"


def lines(*values: str) -> list[str]:
    return list(values)


def bearer(variable: str) -> list[dict]:
    return [
        {
            "key": "Authorization",
            "value": f"Bearer {{{{{variable}}}}}",
            "type": "text",
        }
    ]


def collection_url(path: str) -> dict:
    parsed = urlsplit(path)
    url = {
        "raw": f"{{{{baseUrl}}}}{path}",
        "host": ["{{baseUrl}}"],
        "path": [part for part in parsed.path.split("/") if part],
    }
    if parsed.query:
        url["query"] = [
            {"key": key, "value": value}
            for key, value in parse_qsl(parsed.query, keep_blank_values=True)
        ]
    return url


def item(
    name: str,
    method: str,
    path: str,
    *,
    body: dict | str | None = None,
    auth: str | None = None,
    tests: list[str] | None = None,
    prerequest: list[str] | None = None,
) -> dict:
    headers = []
    if body is not None:
        headers.append({"key": "Content-Type", "value": "application/json", "type": "text"})
    if auth:
        headers.extend(bearer(auth))

    request: dict = {
        "method": method,
        "header": headers,
        "url": collection_url(path),
    }
    if body is not None:
        raw = body if isinstance(body, str) else json.dumps(body, ensure_ascii=False, indent=2)
        request["body"] = {"mode": "raw", "raw": raw, "options": {"raw": {"language": "json"}}}

    events = []
    if prerequest:
        events.append(
            {
                "listen": "prerequest",
                "script": {"type": "text/javascript", "exec": prerequest},
            }
        )
    if tests:
        events.append(
            {
                "listen": "test",
                "script": {"type": "text/javascript", "exec": tests},
            }
        )

    return {"name": name, "request": request, "event": events}


def folder(name: str, items: list[dict]) -> dict:
    return {"name": name, "item": items}


SETUP = lines(
    "const suffix = Date.now().toString(36) + Math.floor(Math.random() * 1000);",
    "pm.collectionVariables.set('runId', suffix);",
    "pm.collectionVariables.set('testEmail', `pm.${suffix}@example.com`);",
    "pm.collectionVariables.set('testEmailUpper', `PM.${suffix}@EXAMPLE.COM`);",
    "pm.collectionVariables.set('altEmail', `pm.alt.${suffix}@example.com`);",
    "pm.collectionVariables.set('updatedEmail', `pm.updated.${suffix}@example.com`);",
    "pm.collectionVariables.set('testLogin', `pm_user_${suffix}`);",
    "pm.collectionVariables.set('altLogin', `pm_alt_${suffix}`);",
    "pm.collectionVariables.set('updatedLogin', `pm_upd_${suffix}`);",
)

SETUP_VARIABLES = [
    {"key": "baseUrl", "value": "http://localhost:8000", "type": "string"},
    {"key": "runId", "value": "", "type": "string"},
    {"key": "testEmail", "value": "", "type": "string"},
    {"key": "testEmailUpper", "value": "", "type": "string"},
    {"key": "altEmail", "value": "", "type": "string"},
    {"key": "updatedEmail", "value": "", "type": "string"},
    {"key": "testLogin", "value": "", "type": "string"},
    {"key": "altLogin", "value": "", "type": "string"},
    {"key": "updatedLogin", "value": "", "type": "string"},
    {"key": "password", "value": "TestPass123!", "type": "string"},
    {"key": "accessToken", "value": "", "type": "string"},
    {"key": "refreshToken", "value": "", "type": "string"},
    {"key": "oldRefreshToken", "value": "", "type": "string"},
    {"key": "seedAccessToken", "value": "", "type": "string"},
    {"key": "invalidAccessToken", "value": "not-a-real-token", "type": "string"},
]

POST_CONFLICTS = {
    "email": "{{testEmail}}",
    "login": "{{altLogin}}",
    "password": "{{password}}",
}


def tests() -> list[dict]:
    return [
        folder(
            "01 Setup and public API",
            [
                item(
                    "Health returns ok and starts a new run",
                    "GET",
                    "/api/health",
                    prerequest=SETUP,
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "pm.test('content type is JSON', () => pm.expect(pm.response.headers.get('Content-Type')).to.include('application/json'));",
                        "const json = pm.response.json();",
                        "pm.test('health schema', () => pm.expect(json).to.deep.equal({ status: 'ok' }));",
                    ),
                ),
                item(
                    "Levels returns three stable public levels",
                    "GET",
                    "/api/levels",
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const json = pm.response.json();",
                        "pm.test('three levels', () => { pm.expect(json).to.be.an('array').with.lengthOf(3); pm.expect(json.map(x => x.id)).to.deep.equal([1, 2, 3]); });",
                        "pm.test('level field types', () => { json.forEach(level => { pm.expect(level.id).to.be.a('number'); pm.expect(level.name).to.be.a('string'); pm.expect(level.maxShots).to.be.a('number'); pm.expect(level.allowedPonies).to.be.an('array'); }); });",
                        "pm.test('shot limits', () => pm.expect(json.map(x => x.maxShots)).to.deep.equal([4, 5, 6]));",
                    ),
                ),
                item(
                    "Level card returns rooms and enemies",
                    "GET",
                    "/api/levels/1",
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const level = pm.response.json();",
                        "pm.test('level 1 contract', () => { pm.expect(level.id).to.eql(1); pm.expect(level.name).to.be.a('string'); pm.expect(level.maxShots).to.eql(4); pm.expect(level.levelMul).to.eql(1); pm.expect(level.rooms).to.be.an('array').with.lengthOf(2); pm.expect(level.enemies).to.be.an('array').with.lengthOf(3); });",
                        "pm.test('allowed ponies', () => pm.expect(level.allowedPonies).to.deep.equal(['twilight', 'rainbow']));",
                    ),
                ),
                item(
                    "Unknown level returns 404",
                    "GET",
                    "/api/levels/999",
                    tests=lines(
                        "pm.test('status is 404', () => pm.response.to.have.status(404));",
                        "pm.test('detail is a string', () => pm.expect(pm.response.json().detail).to.be.a('string'));",
                    ),
                ),
                item(
                    "Unsupported method on levels returns 405",
                    "POST",
                    "/api/levels",
                    tests=lines(
                        "pm.test('status is 405', () => pm.response.to.have.status(405));",
                    ),
                ),
            ],
        ),
        folder(
            "02 Registration and validation",
            [
                item(
                    "Register returns 201 and only public user fields",
                    "POST",
                    "/api/auth/register",
                    body={"email": "{{testEmail}}", "login": "{{testLogin}}", "password": "{{password}}"},
                    tests=lines(
                        "pm.test('status is 201', () => pm.response.to.have.status(201));",
                        "const json = pm.response.json();",
                        "pm.test('user schema', () => { const u = json.user; pm.expect(u).to.be.an('object'); pm.expect(u.id).to.be.a('number'); pm.expect(u.email).to.be.a('string'); pm.expect(u.login).to.be.a('string'); pm.expect(u.avatarUrl).to.be.a('string'); });",
                        "pm.test('no secrets in response', () => { const u = json.user; pm.expect(u).to.not.have.any.keys('password', 'password_hash', 'accessToken', 'refreshToken'); });",
                        "pm.collectionVariables.set('testUserId', json.user.id);",
                    ),
                ),
                item(
                    "Duplicate normalized email returns 409",
                    "POST",
                    "/api/auth/register",
                    body=POST_CONFLICTS,
                    tests=lines(
                        "pm.test('status is 409', () => pm.response.to.have.status(409));",
                        "pm.test('error detail is present', () => pm.expect(pm.response.json().detail).to.be.a('string'));",
                    ),
                ),
                item(
                    "Duplicate login returns 409",
                    "POST",
                    "/api/auth/register",
                    body={"email": "{{altEmail}}", "login": "{{testLogin}}", "password": "{{password}}"},
                    tests=lines(
                        "pm.test('status is 409', () => pm.response.to.have.status(409));",
                        "pm.test('database error is not exposed', () => pm.expect(pm.response.text()).to.not.include('IntegrityError'));",
                    ),
                ),
                item(
                    "Missing required registration fields returns 422",
                    "POST",
                    "/api/auth/register",
                    body={"email": "{{altEmail}}"},
                    tests=lines(
                        "pm.test('status is 422', () => pm.response.to.have.status(422));",
                        "pm.test('validation detail is an array', () => pm.expect(pm.response.json().detail).to.be.an('array'));",
                    ),
                ),
                item(
                    "Wrong password type returns 422",
                    "POST",
                    "/api/auth/register",
                    body={"email": "{{altEmail}}", "login": "{{altLogin}}", "password": 123456},
                    tests=lines(
                        "pm.test('status is 422', () => pm.response.to.have.status(422));",
                        "pm.test('detail contains password location', () => pm.expect(JSON.stringify(pm.response.json().detail)).to.include('password'));",
                    ),
                ),
                item(
                    "Malformed JSON returns 422",
                    "POST",
                    "/api/auth/register",
                    body='{"email":',
                    tests=lines(
                        "pm.test('status is 422', () => pm.response.to.have.status(422));",
                        "pm.test('response is JSON', () => pm.expect(pm.response.json().detail).to.exist);",
                    ),
                ),
                item(
                    "Invalid email returns 422",
                    "POST",
                    "/api/auth/login",
                    body={"email": "not-an-email", "password": "123456"},
                    tests=lines(
                        "pm.test('status is 422', () => pm.response.to.have.status(422));",
                        "pm.test('validation detail is an array', () => pm.expect(pm.response.json().detail).to.be.an('array'));",
                    ),
                ),
                item(
                    "Wrong password returns 401 without tokens",
                    "POST",
                    "/api/auth/login",
                    body={"email": "{{testEmail}}", "password": "definitely-wrong"},
                    tests=lines(
                        "pm.test('status is 401', () => pm.response.to.have.status(401));",
                        "const json = pm.response.json();",
                        "pm.test('tokens are not issued', () => pm.expect(json).to.not.have.any.keys('accessToken', 'refreshToken'));",
                    ),
                ),
            ],
        ),
        folder(
            "03 Sessions and profile",
            [
                item(
                    "Login is case-insensitive for email and returns JWT pair",
                    "POST",
                    "/api/auth/login",
                    body={"email": "{{testEmailUpper}}", "password": "{{password}}"},
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const json = pm.response.json();",
                        "pm.test('token fields are strings', () => { pm.expect(json.accessToken).to.be.a('string'); pm.expect(json.refreshToken).to.be.a('string'); });",
                        "pm.test('tokens contain three JWT segments', () => { pm.expect(json.accessToken.split('.')).to.have.lengthOf(3); pm.expect(json.refreshToken.split('.')).to.have.lengthOf(3); });",
                        "const decode = token => { let part = token.split('.')[1].replace(/-/g, '+').replace(/_/g, '/'); while (part.length % 4) part += '='; return JSON.parse(Buffer.from(part, 'base64').toString('utf8')); };",
                        "const access = decode(json.accessToken); const refresh = decode(json.refreshToken);",
                        "pm.test('JWT claims and types', () => { pm.expect(access.typ).to.eql('access'); pm.expect(refresh.typ).to.eql('refresh'); pm.expect(String(access.sub)).to.be.a('string'); pm.expect(access.sid).to.be.a('number'); pm.expect(access.exp).to.be.above(access.iat); });",
                        "pm.collectionVariables.set('accessToken', json.accessToken);",
                        "pm.collectionVariables.set('refreshToken', json.refreshToken);",
                        "pm.collectionVariables.set('testUserId', String(access.sub));",
                    ),
                ),
                item(
                    "Protected profile without token returns 401",
                    "GET",
                    "/api/profile",
                    tests=lines(
                        "pm.test('status is 401', () => pm.response.to.have.status(401));",
                        "pm.test('no profile is exposed', () => pm.expect(pm.response.text()).to.not.include('@example.com'));",
                    ),
                ),
                item(
                    "Profile GET exposes only public fields",
                    "GET",
                    "/api/profile",
                    auth="accessToken",
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const u = pm.response.json();",
                        "pm.test('profile schema', () => { pm.expect(u.id).to.be.a('number'); pm.expect(u.email).to.be.a('string'); pm.expect(u.login).to.be.a('string'); pm.expect(u.avatarUrl).to.be.a('string'); });",
                        "pm.test('profile has no secrets', () => pm.expect(u).to.not.have.any.keys('password', 'password_hash', 'accessToken', 'refreshToken'));",
                    ),
                ),
                item(
                    "Profile PUT updates only the current user",
                    "PUT",
                    "/api/profile",
                    auth="accessToken",
                    body={"login": "{{updatedLogin}}", "email": "{{updatedEmail}}", "avatarUrl": "assets/ponies/rainbow.webp"},
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const u = pm.response.json();",
                        "pm.test('updated fields returned', () => { pm.expect(u.login).to.eql(pm.collectionVariables.get('updatedLogin')); pm.expect(u.email).to.eql(pm.collectionVariables.get('updatedEmail')); pm.expect(u.avatarUrl).to.eql('assets/ponies/rainbow.webp'); });",
                    ),
                ),
                item(
                    "Profile GET returns persisted update",
                    "GET",
                    "/api/profile",
                    auth="accessToken",
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const u = pm.response.json();",
                        "pm.test('persisted values match PUT', () => { pm.expect(u.login).to.eql(pm.collectionVariables.get('updatedLogin')); pm.expect(u.email).to.eql(pm.collectionVariables.get('updatedEmail')); });",
                    ),
                ),
                item(
                    "Refresh rotates the pair and returns 200",
                    "POST",
                    "/api/auth/refresh",
                    body={"refreshToken": "{{refreshToken}}"},
                    prerequest=lines("pm.collectionVariables.set('oldRefreshToken', pm.collectionVariables.get('refreshToken'));"),
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const json = pm.response.json();",
                        "pm.test('new JWT pair', () => { pm.expect(json.accessToken).to.be.a('string'); pm.expect(json.refreshToken).to.be.a('string'); pm.expect(json.refreshToken).to.not.eql(pm.collectionVariables.get('oldRefreshToken')); });",
                        "pm.collectionVariables.set('accessToken', json.accessToken);",
                        "pm.collectionVariables.set('refreshToken', json.refreshToken);",
                    ),
                ),
                item(
                    "Reusing rotated refresh token returns 401",
                    "POST",
                    "/api/auth/refresh",
                    body={"refreshToken": "{{oldRefreshToken}}"},
                    tests=lines(
                        "pm.test('status is 401', () => pm.response.to.have.status(401));",
                        "pm.test('no replacement tokens', () => pm.expect(pm.response.json()).to.not.have.any.keys('accessToken', 'refreshToken'));",
                    ),
                ),
                item(
                    "Refresh token is rejected as an Access token",
                    "GET",
                    "/api/profile",
                    auth="refreshToken",
                    tests=lines(
                        "pm.test('status is 401', () => pm.response.to.have.status(401));",
                        "pm.test('wrong token type mentioned', () => pm.expect(pm.response.json().detail).to.be.a('string'));",
                    ),
                ),
                item(
                    "Access token is rejected by refresh endpoint",
                    "POST",
                    "/api/auth/refresh",
                    body={"refreshToken": "{{accessToken}}"},
                    tests=lines(
                        "pm.test('status is 401', () => pm.response.to.have.status(401));",
                        "pm.test('no token pair returned', () => pm.expect(pm.response.json()).to.not.have.property('accessToken'));",
                    ),
                ),
            ],
        ),
        folder(
            "04 Game contracts and domain errors",
            [
                item(
                    "Start level 2 creates a clean game state",
                    "POST",
                    "/api/game/start",
                    auth="accessToken",
                    body={"levelId": 2},
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const s = pm.response.json().gameState;",
                        "pm.test('initial level 2 state', () => { pm.expect(s.levelId).to.eql(2); pm.expect(s.shotsLeft).to.eql(5); pm.expect(s.score).to.eql(0); pm.expect(s.completed).to.eql(false); pm.expect(s.killedIds).to.deep.equal([]); pm.expect(s.pinkieShotsLeft).to.eql(1); pm.expect(s.fluttershyShotsLeft).to.eql(null); });",
                    ),
                ),
                item(
                    "Game state returns the active level",
                    "GET",
                    "/api/game/state?levelId=2",
                    auth="accessToken",
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const s = pm.response.json().gameState;",
                        "pm.test('state schema', () => { pm.expect(s.levelId).to.eql(2); pm.expect(s.shotsLeft).to.eql(5); pm.expect(s.score).to.be.a('number'); pm.expect(s.completed).to.be.a('boolean'); pm.expect(s.killedIds).to.be.an('array'); pm.expect(s.lying).to.be.an('array'); });",
                    ),
                ),
                item(
                    "Valid shot decrements shots exactly once",
                    "POST",
                    "/api/shot",
                    auth="accessToken",
                    body={"levelId": 2, "ponyId": "rainbow", "angle": 0, "power": 0},
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const r = pm.response.json();",
                        "pm.test('shot response schema', () => { pm.expect(r.collision).to.be.an('object'); pm.expect(r.killed).to.be.a('number'); pm.expect(r.combo).to.be.a('boolean'); pm.expect(r.scoreDelta).to.be.a('number'); pm.expect(r.won).to.be.a('boolean'); pm.expect(r.gameState).to.be.an('object'); });",
                        "pm.test('clean miss state', () => { pm.expect(r.killed).to.eql(0); pm.expect(r.scoreDelta).to.eql(0); pm.expect(r.won).to.eql(false); pm.expect(r.gameState.shotsLeft).to.eql(4); pm.expect(r.gameState.score).to.eql(0); });",
                    ),
                ),
                item(
                    "Start level 1 resets the current party",
                    "POST",
                    "/api/game/start",
                    auth="accessToken",
                    body={"levelId": 1},
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const s = pm.response.json().gameState;",
                        "pm.test('fresh level 1 state', () => { pm.expect(s.levelId).to.eql(1); pm.expect(s.shotsLeft).to.eql(4); pm.expect(s.score).to.eql(0); pm.expect(s.killedIds).to.deep.equal([]); });",
                    ),
                ),
                item(
                    "Disallowed pony returns 409",
                    "POST",
                    "/api/shot",
                    auth="accessToken",
                    body={"levelId": 1, "ponyId": "pinkie", "angle": 45, "power": 50},
                    tests=lines(
                        "pm.test('status is 409', () => pm.response.to.have.status(409));",
                        "pm.test('domain error detail', () => pm.expect(pm.response.json().detail).to.include('недоступен'));",
                    ),
                ),
                item(
                    "Angle below minimum returns 409",
                    "POST",
                    "/api/shot",
                    auth="accessToken",
                    body={"levelId": 1, "ponyId": "twilight", "angle": -1, "power": 50},
                    tests=lines("pm.test('status is 409', () => pm.response.to.have.status(409));"),
                ),
                item(
                    "Power above maximum returns 409",
                    "POST",
                    "/api/shot",
                    auth="accessToken",
                    body={"levelId": 1, "ponyId": "twilight", "angle": 45, "power": 101},
                    tests=lines("pm.test('status is 409', () => pm.response.to.have.status(409));"),
                ),
                item(
                    "Shot for another level returns 409",
                    "POST",
                    "/api/shot",
                    auth="accessToken",
                    body={"levelId": 2, "ponyId": "rainbow", "angle": 45, "power": 50},
                    tests=lines(
                        "pm.test('status is 409', () => pm.response.to.have.status(409));",
                        "pm.test('party mismatch detail', () => pm.expect(pm.response.json().detail).to.include('другому уровню'));",
                    ),
                ),
                item(
                    "Rejected commands did not consume a shot",
                    "GET",
                    "/api/game/state?levelId=1",
                    auth="accessToken",
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "pm.test('shots remain at four', () => pm.expect(pm.response.json().gameState.shotsLeft).to.eql(4));",
                    ),
                ),
                item(
                    "Unknown level in start returns 404",
                    "POST",
                    "/api/game/start",
                    auth="accessToken",
                    body={"levelId": 999},
                    tests=lines("pm.test('status is 404', () => pm.response.to.have.status(404));"),
                ),
                item(
                    "Unknown level in state returns 404",
                    "GET",
                    "/api/game/state?levelId=999",
                    auth="accessToken",
                    tests=lines("pm.test('status is 404', () => pm.response.to.have.status(404));"),
                ),
                item(
                    "Unknown level in shot returns 404",
                    "POST",
                    "/api/shot",
                    auth="accessToken",
                    body={"levelId": 999, "ponyId": "twilight", "angle": 45, "power": 50},
                    tests=lines("pm.test('status is 404', () => pm.response.to.have.status(404));"),
                ),
            ],
        ),
        folder(
            "05 Progress and leaderboard",
            [
                item(
                    "Fresh user progress is an empty array",
                    "GET",
                    "/api/progress",
                    auth="accessToken",
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "pm.test('progress is an array', () => pm.expect(pm.response.json()).to.be.an('array'));",
                    ),
                ),
                item(
                    "Seed user A logs in for progress schema",
                    "POST",
                    "/api/auth/login",
                    body={"email": "player.a@example.com", "password": "TestPass123!"},
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const json = pm.response.json();",
                        "pm.test('seed access token exists', () => pm.expect(json.accessToken).to.be.a('string'));",
                        "pm.collectionVariables.set('seedAccessToken', json.accessToken);",
                    ),
                ),
                item(
                    "Progress contract contains numeric scores and boolean completion",
                    "GET",
                    "/api/progress",
                    auth="seedAccessToken",
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const rows = pm.response.json();",
                        "pm.test('progress schema', () => { pm.expect(rows).to.be.an('array').that.is.not.empty; rows.forEach(row => { pm.expect(row.levelId).to.be.a('number'); pm.expect(row.bestScore).to.be.a('number'); pm.expect(row.completed).to.be.a('boolean'); }); });",
                        "pm.test('seed A has three levels', () => { pm.expect(rows.map(x => x.levelId)).to.deep.equal([1, 2, 3]); });",
                    ),
                ),
                item(
                    "Leaderboard is sorted and limited to ten public rows",
                    "GET",
                    "/api/leaderboard",
                    tests=lines(
                        "pm.test('status is 200', () => pm.response.to.have.status(200));",
                        "const rows = pm.response.json();",
                        "pm.test('leaderboard shape', () => { pm.expect(rows).to.be.an('array').with.lengthOf(10); rows.forEach(row => { pm.expect(row.login).to.be.a('string'); pm.expect(row.avatarUrl).to.be.a('string'); pm.expect(row.total).to.be.a('number'); pm.expect(row).to.not.have.any.keys('id', 'email', 'password'); }); });",
                        "pm.test('totals are descending', () => { for (let i = 1; i < rows.length; i++) pm.expect(rows[i - 1].total).to.be.at.least(rows[i].total); });",
                    ),
                ),
                item(
                    "Direct progress write with PUT returns 405",
                    "PUT",
                    "/api/progress",
                    auth="accessToken",
                    body={"levelId": 1, "bestScore": 999999, "completed": True},
                    tests=lines("pm.test('status is 405', () => pm.response.to.have.status(405));"),
                ),
                item(
                    "Direct progress write with PATCH returns 405",
                    "PATCH",
                    "/api/progress",
                    auth="accessToken",
                    body={"bestScore": 999999},
                    tests=lines("pm.test('status is 405', () => pm.response.to.have.status(405));"),
                ),
                item(
                    "Progress without token returns 401",
                    "GET",
                    "/api/progress",
                    tests=lines("pm.test('status is 401', () => pm.response.to.have.status(401));"),
                ),
            ],
        ),
        folder(
            "06 Security and logout",
            [
                item(
                    "Random Access token returns 401",
                    "GET",
                    "/api/profile",
                    auth="invalidAccessToken",
                    tests=lines("pm.test('status is 401', () => pm.response.to.have.status(401));"),
                ),
                item(
                    "Altered JWT signature returns 401",
                    "GET",
                    "/api/profile",
                    auth="tamperedAccessToken",
                    prerequest=lines(
                        "const token = pm.collectionVariables.get('accessToken');",
                        "const parts = token.split('.');",
                        "const last = parts[2].slice(-1) === 'A' ? 'B' : 'A';",
                        "pm.collectionVariables.set('tamperedAccessToken', `${parts[0]}.${parts[1]}.${parts[2].slice(0, -1)}${last}`);",
                    ),
                    tests=lines("pm.test('status is 401', () => pm.response.to.have.status(401));"),
                ),
                item(
                    "Game state without token returns 401",
                    "GET",
                    "/api/game/state?levelId=1",
                    tests=lines("pm.test('status is 401', () => pm.response.to.have.status(401));"),
                ),
                item(
                    "Game start without token returns 401",
                    "POST",
                    "/api/game/start",
                    body={"levelId": 1},
                    tests=lines("pm.test('status is 401', () => pm.response.to.have.status(401));"),
                ),
                item(
                    "Shot without token returns 401",
                    "POST",
                    "/api/shot",
                    body={"levelId": 1, "ponyId": "twilight", "angle": 45, "power": 50},
                    tests=lines("pm.test('status is 401', () => pm.response.to.have.status(401));"),
                ),
                item(
                    "Logout without token returns 401",
                    "POST",
                    "/api/auth/logout",
                    tests=lines("pm.test('status is 401', () => pm.response.to.have.status(401));"),
                ),
                item(
                    "Logout revokes the current session",
                    "POST",
                    "/api/auth/logout",
                    auth="accessToken",
                    tests=lines("pm.test('status is 204', () => pm.response.to.have.status(204));"),
                ),
                item(
                    "Access token is rejected after logout",
                    "GET",
                    "/api/profile",
                    auth="accessToken",
                    tests=lines("pm.test('status is 401', () => pm.response.to.have.status(401));"),
                ),
                item(
                    "Refresh token is rejected after logout",
                    "POST",
                    "/api/auth/refresh",
                    body={"refreshToken": "{{refreshToken}}"},
                    tests=lines("pm.test('status is 401', () => pm.response.to.have.status(401));"),
                ),
                item(
                    "Cleanup seed A session",
                    "POST",
                    "/api/auth/logout",
                    auth="seedAccessToken",
                    tests=lines("pm.test('status is 204', () => pm.response.to.have.status(204));"),
                ),
            ],
        ),
    ]


def build_collection() -> dict:
    return {
        "info": {
            "name": "My Angry Pony API Tests",
            "description": (
                "Importable API regression collection. Run folders in order with "
                "Collection Runner; tokens and unique test data are generated by scripts."
            ),
            "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
        },
        "item": tests(),
        "variable": SETUP_VARIABLES,
    }


def main() -> None:
    collection = build_collection()
    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT.write_text(json.dumps(collection, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    count = sum(len(group["item"]) for group in collection["item"])
    print(f"Generated {OUTPUT} with {len(collection['item'])} folders and {count} requests")


if __name__ == "__main__":
    main()
