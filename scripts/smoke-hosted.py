"""Validate the hosted app through real HTTP sessions without external credentials."""
import json
import os
import time
import urllib.parse
import urllib.request
import urllib.error
import http.cookiejar
import http.client

BASE = os.getenv("SMOKE_BASE", "http://localhost:10000").rstrip("/")
def call(client, path, data=None, form=False):
    if data is None:
        req = urllib.request.Request(BASE + path)
    else:
        payload = urllib.parse.urlencode(data).encode() if form else json.dumps(data).encode()
        req = urllib.request.Request(BASE+path, data=payload, headers={
            "Origin": BASE, "Content-Type": "application/x-www-form-urlencoded" if form else "application/json"
        })
    with client.open(req, timeout=20) as r:
        return r.status, json.loads(r.read())
def guest():
    c=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    _, csrf=call(c,"/api/auth/csrf")
    call(c,"/api/auth/callback/demo",{"csrfToken":csrf["csrfToken"],"code":"demo","callbackUrl":BASE,"json":"true"},form=True)
    _, session=call(c,"/api/auth/session")
    assert session["user"]["id"].startswith("demo:guest-"), session
    return c, session["user"]["id"]
for _ in range(40):
    try:
        _, health=call(urllib.request.build_opener(),"/api/health")
        assert health["database"] and health["cache"] and health["model"]
        break
    except (OSError, http.client.HTTPException, ValueError, AssertionError, KeyError):
        time.sleep(3)
else: raise RuntimeError("Hosted profile health never became ready")
a,aid=guest(); b,bid=guest()
assert aid!=bid
_, created=call(a,"/api/service/changes",{"title":"Fictional change","product":"Demonstration tablet","market":"Fictional market","description":"Transfer sterile filling to a new production line. Multiple functions affected and impact assessment is pending."})
_, data=call(a,"/api/service/changes"); assert any(c["id"]==created["id"] for c in data)
_, data=call(b,"/api/service/changes"); assert not any(c["id"]==created["id"] for c in data)
try:
    call(b,f"/api/service/changes/{created['id']}/review",{"area":"Manufacturing","decision":"In review","completed":[],"note":"Unauthorized review"})
    raise AssertionError("Guest B reached Guest A's record")
except urllib.error.HTTPError as ex:
    assert ex.code==404
print("Hosted health, two independent guest sign-ins, creation and isolation passed.")
