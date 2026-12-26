import os, tempfile, pathlib, time, hmac, hashlib, base64, json
import pytest
from fastapi.testclient import TestClient

tmp = tempfile.TemporaryDirectory()
os.environ["DATABASE_URL"] = "sqlite:///" + str(pathlib.Path(tmp.name)/"test.db")
os.environ["SERVICE_SECRET"] = "test-only-secret-not-for-production-1234"
os.environ["REDIS_URL"] = "redis://127.0.0.1:1/0"
from app.main import app
from app import main
from app.ml import train, ARTIFACTS, Predictor, dataset

class MemoryCache:
    def __init__(self): self.data={}
    def get(self,key): return self.data.get(key)
    def setex(self,key,ttl,value): self.data[key]=value
    def ping(self): return True

def headers(sub="google:alice", exp=None, org=None):
    claims={"sub":sub,"email":sub.replace(":","_")+"@example.invalid","name":"Test customer","exp":exp or int(time.time())+60}
    if org is not None: claims["organization"]=org
    payload=base64.urlsafe_b64encode(json.dumps(claims).encode()).decode().rstrip("=")
    signature=hmac.new(os.environ["SERVICE_SECRET"].encode(),payload.encode(),hashlib.sha256).hexdigest()
    return {"X-Identity":payload+"."+signature}

example={"title":"Manufacturing site transfer","product":"Demo Tablet","market":"Fictional India","description":"Transfer sterile filling to a new production line. Multiple functions affected and impact assessment is pending."}

@pytest.fixture(scope="module")
def client():
    if not (ARTIFACTS/"models.joblib").exists(): train()
    main.CACHE=MemoryCache()
    with TestClient(app) as c: yield c

def test_health(client):
    r=client.get("/health")
    assert r.status_code==200 and r.json()["database"] and r.json()["model"]

def test_auth_and_expiry(client):
    assert client.get("/v1/changes").status_code==401
    assert client.get("/v1/changes",headers={"X-Identity":"invalid.fake"}).status_code==401
    assert client.get("/v1/changes",headers=headers(exp=int(time.time())-100)).status_code==401
    assert client.get("/v1/me",headers=headers()).status_code==200

def test_create_cache_and_isolation(client):
    r=client.post("/v1/changes",json=example,headers=headers())
    assert r.status_code==201
    c=r.json()
    assert c["prediction"]["requires_human_review"] is True and c["evidence"]
    r2=client.post("/v1/changes",json=example,headers=headers())
    assert r2.status_code==201
    audit=client.get("/v1/audit",headers=headers()).json()
    assert audit[0]["detail"]["cache_hit"] is True
    assert client.get("/v1/changes",headers=headers("google:bob")).json()==[]
    assert client.post(f"/v1/changes/{c['id']}/review",headers=headers("google:bob"),json={"area":"Manufacturing","note":"Not permitted", "decision":"In review","completed":[]}).status_code==404

def test_review_readiness_and_audit(client):
    c=client.post("/v1/changes",headers=headers("google:reviewer"),json=example).json()
    body={"area":c["area"],"decision":"Evidence ready","note":"Fictional evidence reviewed","completed":[]}
    assert client.post(f"/v1/changes/{c['id']}/review",headers=headers("google:reviewer"),json=body).status_code==409
    if c["area"]=="Manual triage":
        updated=client.post(f"/v1/changes/{c['id']}/review",headers=headers("google:reviewer"),json={**body,"area":"Manufacturing","decision":"In review"}).json()
        c=updated; body["area"]="Manufacturing"
    body["completed"]=list(range(len(c["evidence"])))
    r=client.post(f"/v1/changes/{c['id']}/review",headers=headers("google:reviewer"),json=body)
    assert r.status_code==200 and r.json()["status"]=="Evidence ready"
    assert all(e["done"] for e in r.json()["evidence"])
    assert client.get("/v1/audit",headers=headers("google:reviewer")).json()[0]["action"]=="change.reviewed"

def test_validation(client):
    assert client.post("/v1/changes",headers=headers(),json={**example,"description":"short"}).status_code==422
    assert client.post("/v1/changes",headers=headers(),json={**example,"title":" "}).status_code==422

def test_demo_billing_idempotency(client):
    h=headers("google:billing")
    for _ in range(2): assert client.post("/v1/billing/demo-upgrade",headers=h,json={}).status_code==200
    result=client.get("/v1/billing",headers=h).json()
    assert result["demo_only"] and len(result["invoices"])==1 and result["invoices"][0]["amount_paise"]==499900
    assert client.get("/v1/billing",headers=headers("google:other")).json()["invoices"]==[]

def test_models_and_abstention(client):
    result=client.get("/v1/model",headers=headers()).json()
    assert result["test_samples"]>0 and result["held_out_priority_templates"]>0
    prediction=Predictor().predict("zxq jjjzz no meaningful input")
    assert prediction["requires_human_review"] and prediction["abstained"]


def test_area_correction_resets_evidence(client):
    h=headers("google:corrector")
    c=client.post("/v1/changes",headers=h,json=example).json()
    area="Quality Control" if c["area"]!="Quality Control" else "Supply Chain"
    body={"area":area,"decision":"Evidence ready","note":"Corrected by human","completed":list(range(len(c["evidence"])))}
    assert client.post(f"/v1/changes/{c['id']}/review",headers=h,json=body).status_code==409
    r=client.post(f"/v1/changes/{c['id']}/review",headers=h,json={**body,"decision":"In review"})
    assert r.status_code==200 and r.json()["area"]==area and not any(e["done"] for e in r.json()["evidence"])


def test_public_guest_quota_and_isolation(client):
    guest = headers("demo:guest-test")
    other = headers("demo:guest-other")
    for _ in range(10):
        assert client.post("/v1/changes", headers=guest, json=example).status_code == 201
    assert client.post("/v1/changes", headers=guest, json=example).status_code == 429
    assert client.get("/v1/changes", headers=other).json() == []


def test_persistent_account_signup_login_and_service_scope(client):
    auth = headers("internal:account-auth")
    email = "qa-persistent@example.invalid"
    body = {"name":"QA demonstration","email":email,"password":"fictional-test-password-42"}
    assert client.post("/v1/auth/signup",headers=headers("demo:guest-other"),json=body).status_code==403
    assert client.post("/v1/auth/signup",headers=auth,json={**body,"password":"short"}).status_code==422
    r=client.post("/v1/auth/signup",headers=auth,json=body)
    assert r.status_code==201 and "password_hash" not in r.json()
    created=r.json(); assert created["email_verified"] is False
    assert client.post("/v1/auth/signup",headers=auth,json={**body,"email":email.upper()}).status_code==409
    assert client.post("/v1/auth/login",headers=auth,json={"email":email,"password":"wrong-password"}).status_code==401
    logged=client.post("/v1/auth/login",headers=auth,json={"email":email.upper(),"password":body["password"]})
    assert logged.status_code==200 and logged.json()["id"]==created["id"]
    assert client.get("/v1/changes",headers=auth).status_code==403
    from app.db import Account, SessionLocal
    with SessionLocal() as db:
        acc=db.get(Account,created["id"])
        assert acc.password_hash.startswith("scrypt$") and body["password"] not in acc.password_hash


def test_organization_creation_persistence_and_isolation(client):
    owner="account:synthetic-owner"
    other="account:synthetic-other"
    guest="demo:guest-organization"
    assert client.post("/v1/organizations",headers=headers(guest),json={"name":"Forbidden"}).status_code==403
    assert client.get("/v1/organizations",headers=headers(guest)).json()=={"eligible":False,"organizations":[]}
    assert client.post("/v1/organizations",headers=headers(owner),json={"name":" "}).status_code==422
    personal=client.post("/v1/changes",headers=headers(owner),json=example).json()
    r=client.post("/v1/organizations",headers=headers(owner),json={"name":" Fictional Pharma A "})
    assert r.status_code==201, r.text
    org=r.json()
    assert org["name"]=="Fictional Pharma A" and org["role"]=="admin"
    org_id=org["id"]
    # Simulates a fresh request/session with the same authenticated subject.
    assert org in client.get("/v1/organizations",headers=headers(owner)).json()["organizations"]
    assert client.get("/v1/organizations",headers=headers(other)).json()["organizations"]==[]
    own_scope=headers(owner,org=org_id)
    assert client.get("/v1/changes",headers=own_scope).json()==[]
    assert client.get("/v1/changes",headers=headers(owner)).json()[0]["id"]==personal["id"]
    c=client.post("/v1/changes",headers=own_scope,json=example)
    assert c.status_code==201,c.text
    cid=c.json()["id"]
    for identity in (other,guest):
        foreign=headers(identity,org=org_id)
        expected=403 if identity==guest else 404
        assert client.get("/v1/changes",headers=foreign).status_code==expected
        assert client.post("/v1/changes",headers=foreign,json=example).status_code==expected
        assert client.get("/v1/audit",headers=foreign).status_code==expected
        assert client.get("/v1/billing",headers=foreign).status_code==expected
    assert client.post(f"/v1/changes/{cid}/review",headers=headers(owner),
                       json={"area":"Manufacturing","note":"Wrong scope","decision":"In review","completed":[]}).status_code==404
    assert client.get("/v1/changes",headers=own_scope).json()[0]["id"]==cid
    audit=client.get("/v1/audit",headers=own_scope).json()
    assert audit[0]["detail"]["actor"]==owner and audit[-1]["action"]=="organization.created"
    assert audit[0]["detail"]["cache_hit"] is False  # identical personal input must not reveal cross-tenant cache hits
    assert client.get("/v1/changes",headers=headers(owner,org=True)).status_code==401
    assert client.get("/v1/changes",headers=headers(owner,org="1")).status_code==401


def test_role_permissions_server_side_seeded_memberships(client):
    # Seed artificial memberships directly to validate initial role checks.
    # Invite and membership-management UI/API are separate planned work.
    from app.db import SessionLocal,Membership
    owner="account:role-owner"
    org=client.post("/v1/organizations",headers=headers(owner),json={"name":"Synthetic roles"}).json()
    roles=["requester","reviewer","approver","auditor"]
    with SessionLocal() as db:
        for role in roles:
            db.add(Membership(workspace_id=org["id"],subject="account:role-"+role,role=role))
        db.commit()
    def role_headers(role):return headers("account:role-"+role,org=org["id"])
    c=client.post("/v1/changes",headers=role_headers("requester"),json=example)
    assert c.status_code==201,c.text
    review={"area":c.json()["area"],"decision":"In review","note":"Synthetic review","completed":[]}
    for role in roles:
        h=role_headers(role)
        assert client.get("/v1/changes",headers=h).status_code==200
        assert client.get("/v1/billing",headers=h).status_code==403
        assert client.post("/v1/billing/demo-upgrade",headers=h,json={}).status_code==403
        assert client.get("/v1/audit",headers=h).status_code==(200 if role=="auditor" else 403)
        resp=client.post(f"/v1/changes/{c.json()['id']}/review",headers=h,json=review)
        assert resp.status_code==(200 if role=="reviewer" else 403),resp.text
        if role!="requester": assert client.post("/v1/changes",headers=h,json=example).status_code==403
    with SessionLocal() as db:
        db.delete(db.get(Membership,(org["id"],"account:role-reviewer")))
        db.commit()
    assert client.get("/v1/changes",headers=role_headers("reviewer")).status_code==404
