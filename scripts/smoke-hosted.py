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
        assert health["database"] and health["cache"] and health["model"] and health["schema_version"]==3
        break
    except (OSError, http.client.HTTPException, ValueError, AssertionError, KeyError):
        time.sleep(3)
else: raise RuntimeError("Hosted profile health never became ready")
for path in ("/images/pharma-manufacturing.webp","/images/pharma-quality-inspection.webp"):
    with urllib.request.urlopen(BASE+path,timeout=20) as response:
        assert response.status==200 and response.headers.get("Content-Type","").startswith("image/webp")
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

import secrets
demo_email="qa-"+secrets.token_hex(8)+"@example.invalid"
demo_password=secrets.token_urlsafe(25)
def browser_client():
    return urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
def account_session(c):
    _, csrf=call(c,"/api/auth/csrf")
    call(c,"/api/auth/callback/account",{"csrfToken":csrf["csrfToken"],"email":demo_email,"password":demo_password,"callbackUrl":BASE,"json":"true"},form=True)
    _, session=call(c,"/api/auth/session")
    assert session["user"]["id"].startswith("account:")
    return session["user"]["id"]
c=browser_client()
status,_=call(c,"/api/account/signup",{"name":"Fictional QA","email":demo_email,"password":demo_password})
assert status==201
cid=account_session(c)
_, case=call(c,"/api/service/changes",{"title":"Persistent fictional QA","product":"Demo tablet","market":"Fictional market","description":"A manufacturing site transfer is proposed with evidence review pending."})
d=browser_client()
assert account_session(d)==cid
_, cases=call(d,"/api/service/changes")
assert any(x["id"]==case["id"] for x in cases)
_, guest_cases=call(b,"/api/service/changes")
assert not any(x["id"]==case["id"] for x in guest_cases)
print("Persistent account registration, login from another browser and workspace isolation passed.")

# The public demo must keep personal and organization tenants separate even
# across separate authenticated browser sessions and guessed tenant IDs.
assert call(c,"/api/service/organizations")[1]["eligible"]
assert not call(b,"/api/service/organizations")[1]["eligible"]
status,org=call(c,"/api/service/organizations",{"name":"Fictional QA organization"})
assert status==201 and org["role"]=="admin"
scope="?organization="+str(org["id"])
assert org in call(d,"/api/service/organizations")[1]["organizations"]
assert call(d,"/api/service/changes"+scope)[1]==[]
_,org_case=call(d,"/api/service/changes"+scope,{"title":"Organization QA change","product":"Demo tablet","market":"Fictional market","description":"A fictional organization requests an assessment of a site transfer with validation evidence pending."})
assert any(x["id"]==org_case["id"] for x in call(c,"/api/service/changes"+scope)[1])
assert not any(x["id"]==org_case["id"] for x in call(c,"/api/service/changes")[1])
for client,code in ((b,403),):
    try: call(client,"/api/service/changes"+scope); raise AssertionError("Guest accessed organization")
    except urllib.error.HTTPError as ex: assert ex.code==code
original_email,original_password=demo_email,demo_password
demo_email="qa-foreign-"+secrets.token_hex(8)+"@example.invalid"
demo_password=secrets.token_urlsafe(25)
foreign=browser_client()
assert call(foreign,"/api/account/signup",{"name":"Fictional outsider","email":demo_email,"password":demo_password})[0]==201
account_session(foreign)
try: call(foreign,"/api/service/changes"+scope); raise AssertionError("Other account accessed organization")
except urllib.error.HTTPError as ex: assert ex.code==404
demo_email,demo_password=original_email,original_password
print("Organization creation, persistent membership, personal and tenant isolation passed.")

# Real authenticated HTTP team workflow on the disposable PostgreSQL stack.
def expect_status(client,path,code,data=None):
    try: status,_=call(client,path,data)
    except urllib.error.HTTPError as ex: status=ex.code
    assert status==code,(path,status,code)

_, identity=call(foreign,"/api/service/team/identity")
_, invite=call(c,"/api/service/team/invite"+scope,{"recipient":identity["recipient"],"role":"reviewer"})
assert invite["token"] not in json.dumps(call(c,"/api/service/team"+scope)[1])
expect_status(b,"/api/service/team/accept",403,{"token":invite["token"]})
expect_status(d,"/api/service/team/accept",404,{"token":invite["token"]})
# Separate authenticated cookie sessions for the same invitee race the one-time token.
demo_email="qa-race-"+secrets.token_hex(8)+"@example.invalid"
demo_password=secrets.token_urlsafe(25)
race1=browser_client();race2=browser_client()
assert call(race1,"/api/account/signup",{"name":"Concurrent QA","email":demo_email,"password":demo_password})[0]==201
race_subject=account_session(race1)
assert account_session(race2)==race_subject
_, race_invite=call(c,"/api/service/team/invite"+scope,{"recipient":race_subject,"role":"auditor"})
from concurrent.futures import ThreadPoolExecutor
def race_accept(client):
    try: return call(client,"/api/service/team/accept",{"token":race_invite["token"]})[0]
    except urllib.error.HTTPError as ex: return ex.code
# SQLite fallback is intentionally not the concurrency reference environment.
if os.getenv("SMOKE_SQLITE_FALLBACK")!="true":
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(race_accept,(race1,race2)))==[200,404]
else:
    assert race_accept(race1)==200 and race_accept(race2)==404
assert call(foreign,"/api/service/team/accept",{"token":invite["token"]})[1]["role"]=="reviewer"
expect_status(foreign,"/api/service/team/accept",404,{"token":invite["token"]})
assert any(x["id"]==org_case["id"] for x in call(foreign,"/api/service/changes"+scope)[1])
expect_status(foreign,"/api/service/team"+scope,403)
expect_status(foreign,"/api/service/team/member"+scope,403,{"recipient":identity["recipient"],"role":"admin"})
assert call(c,"/api/service/team/member"+scope,{"recipient":identity["recipient"],"role":"requester"})[0]==200
assert call(c,"/api/service/team/member"+scope,{"recipient":identity["recipient"],"role":None})[0]==200
expect_status(foreign,"/api/service/changes"+scope,404)
audit=call(c,"/api/service/audit"+scope)[1]
assert audit[0]["action"]=="membership.revoked" and audit[0]["detail"]["previous_role"]=="requester"
assert invite["token"] not in json.dumps(audit)
print("Account-bound invitations, single-use token, role change, revocation and audit passed.")
