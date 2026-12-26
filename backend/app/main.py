import base64
import hashlib
import hmac
import json
import os
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from uuid import uuid4
from typing import Annotated, Literal
from fastapi import FastAPI, Depends, Header, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import redis
from .db import Base, engine, Workspace, Organization, Membership, Change, Audit, Invoice, get_db, utcnow
from .ml import Predictor, AREAS, CHECKLISTS, cache_key, ARTIFACTS
from .account_auth import SignupData, LoginData, register, login

SECRET = os.getenv("SERVICE_SECRET", "")
if len(SECRET) < 32:
    raise RuntimeError("Set SERVICE_SECRET to at least 32 random characters")
CACHE = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"), socket_timeout=.6, socket_connect_timeout=.6, decode_responses=True)

@asynccontextmanager
async def lifespan(app):
    Base.metadata.create_all(engine)  # demo bootstrap; managed migrations before production
    app.state.predictor = Predictor()
    yield

app = FastAPI(title="PharmaChange AI", version="0.1.0", lifespan=lifespan)

def decode_identity(x_identity: Annotated[str | None, Header()] = None):
    try:
        payload, signature = x_identity.split(".")
        expected = hmac.new(SECRET.encode(), payload.encode(), hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, signature): raise ValueError()
        claims = json.loads(base64.urlsafe_b64decode(payload + "=" * (-len(payload) % 4)))
        now = int(time.time())
        if not now - 5 <= claims["exp"] <= now + 90: raise ValueError()
        if not isinstance(claims["sub"], str) or not 1 <= len(claims["sub"]) <= 255: raise ValueError()
        if not isinstance(claims["email"], str) or len(claims["email"]) > 255: raise ValueError()
        org = claims.get("organization")
        if org is not None and (type(org) is not int or not 1 <= org <= 2147483647): raise ValueError()
        return claims
    except (AttributeError, TypeError, KeyError, ValueError, UnicodeError):
        raise HTTPException(401, "Invalid service identity") from None

def auth_service(claims=Depends(decode_identity)):
    if claims["sub"] != "internal:account-auth":
        raise HTTPException(403,"Service authorization required")

@app.post("/v1/auth/signup",status_code=201)
def signup_account(body:SignupData, _=Depends(auth_service),db:Session=Depends(get_db)):
    return register(db,CACHE,body)

@app.post("/v1/auth/login")
def login_account(body:LoginData, _=Depends(auth_service),db:Session=Depends(get_db)):
    return login(db,CACHE,body)

def personal_workspace(claims, db: Session):
    if claims["sub"].startswith("internal:"):
        raise HTTPException(403,"Workspace identity required")
    ws = db.scalar(select(Workspace).where(Workspace.subject == claims["sub"]))
    if ws: return ws
    ws = Workspace(subject=claims["sub"], email=claims["email"], name=str(claims.get("name", "Customer"))[:160] or "Customer")
    db.add(ws)
    try: db.commit()
    except IntegrityError:
        db.rollback()
        ws = db.scalar(select(Workspace).where(Workspace.subject == claims["sub"]))
        if not ws: raise
    return ws

ROLE_ACCESS = {
    "read": {"admin", "requester", "reviewer", "approver", "auditor"},
    "create": {"admin", "requester"},
    "review": {"admin", "reviewer"},
    "audit": {"admin", "auditor"},
    "billing": {"admin"},
}

@dataclass
class Scope:
    ws: Workspace
    actor: str
    role: str
    organization: bool

def allow_organization(claims):
    if not claims["sub"].startswith(("account:", "google:")):
        raise HTTPException(403, "Sign in with a persistent account to use organizations")

def scope(claims=Depends(decode_identity), db:Session=Depends(get_db)):
    organization = claims.get("organization")
    if organization is None:
        return Scope(personal_workspace(claims, db), claims["sub"], "admin", False)
    allow_organization(claims)
    membership = db.get(Membership, (organization, claims["sub"]))
    if not membership:
        # Same response for unknown and inaccessible tenant identifiers.
        raise HTTPException(404, "Organization not found")
    ws = db.get(Workspace, organization)
    if not ws or not db.get(Organization, organization):
        raise HTTPException(404, "Organization not found")
    return Scope(ws, claims["sub"], membership.role, True)

def permitted(action):
    def check(current:Scope=Depends(scope)):
        if current.role not in ROLE_ACCESS[action]:
            raise HTTPException(403, "Your organization role does not permit this action")
        return current
    return check

def workspace(current:Scope=Depends(permitted("read"))):
    return current.ws

class OrganizationInput(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]

@app.get("/v1/organizations")
def list_organizations(claims=Depends(decode_identity), db:Session=Depends(get_db)):
    if not claims["sub"].startswith(("account:", "google:")):
        return {"eligible":False, "organizations":[]}
    rows = db.execute(select(Workspace, Membership).join(Membership, Membership.workspace_id==Workspace.id)
                      .where(Membership.subject==claims["sub"]).order_by(Workspace.id)).all()
    return {"eligible":True, "organizations":[{"id":ws.id, "name":ws.name, "role":member.role} for ws,member in rows]}

@app.post("/v1/organizations", status_code=201)
def create_organization(body:OrganizationInput, claims=Depends(decode_identity), db:Session=Depends(get_db)):
    allow_organization(claims)
    # Bound storage for the fictional, free-hosted portfolio environment.
    if db.scalar(select(func.count(Organization.workspace_id)).where(Organization.created_by==claims["sub"])) >= 5:
        raise HTTPException(429, "Demo organization limit reached (5 organizations)")
    ws = Workspace(subject="org:"+str(uuid4()), name=body.name, email="", plan="demo")
    db.add(ws); db.flush()
    db.add(Organization(workspace_id=ws.id, created_by=claims["sub"]))
    db.flush()
    db.add(Membership(workspace_id=ws.id, subject=claims["sub"], role="admin"))
    audit(db,ws,"organization.created",actor=claims["sub"],name=ws.name,role="admin")
    db.commit()
    return {"id":ws.id,"name":ws.name,"role":"admin"}

def audit(db, ws, action, change_id=None, **detail):
    db.add(Audit(workspace_id=ws.id, change_id=change_id, action=action, detail=detail))

def row(c):
    return {"id":c.id,"title":c.title,"product":c.product,"market":c.market,"description":c.description,
            "area":c.area,"priority":c.priority,"prediction":c.prediction,"evidence":c.evidence,"status":c.status,
            "reviewer_note":c.reviewer_note,"created_at":c.created_at,"updated_at":c.updated_at}

def owned(db, ws, cid):
    change = db.scalar(select(Change).where(Change.id == cid, Change.workspace_id == ws.id))
    if not change: raise HTTPException(404, "Change not found")
    return change

CleanText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]
class ChangeInput(BaseModel):
    title: CleanText = Field(max_length=180)
    product: CleanText = Field(max_length=120)
    market: CleanText = Field(max_length=120)
    description: Annotated[str, StringConstraints(strip_whitespace=True, min_length=25, max_length=5000)]

class ReviewInput(BaseModel):
    decision: Literal["Evidence ready", "Changes requested", "In review"]
    area: str = Field(max_length=50)
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=1000)]
    completed: list[int] = Field(max_length=20)

def classify(description, workspace_id):
    model = app.state.predictor
    key = f'workspace:{workspace_id}:' + cache_key(description, model.version)
    try:
        if cached := CACHE.get(key):
            return json.loads(cached), True
    except (redis.RedisError, ValueError): pass
    prediction = model.predict(description)
    try: CACHE.setex(key, 900, json.dumps(prediction))
    except redis.RedisError: pass
    return prediction, False

@app.get("/health")
def health():
    with engine.connect() as conn:
        from sqlalchemy import text
        conn.execute(text("SELECT 1"))
    try: cache = bool(CACHE.ping())
    except redis.RedisError: cache = False
    return {"status":"ok","model":app.state.predictor.version,"cache":cache,"database":True}

@app.get("/v1/me")
def me(ws=Depends(workspace)):
    return {"id":ws.id,"name":ws.name,"email":ws.email,"plan":ws.plan}

@app.get("/v1/changes")
def list_changes(ws=Depends(workspace), db: Session=Depends(get_db)):
    return [row(c) for c in db.scalars(select(Change).where(Change.workspace_id==ws.id).order_by(Change.id.desc()).limit(100))]

@app.post("/v1/changes", status_code=201)
def create_change(body:ChangeInput, current:Scope=Depends(permitted("create")), db:Session=Depends(get_db)):
    ws=current.ws
    limit=50 if current.organization else 10
    if (current.organization or ws.subject.startswith(("demo:guest-","account:"))) and db.scalar(select(func.count(Change.id)).where(Change.workspace_id==ws.id)) >= limit:
        raise HTTPException(429, f"Demo workspace limit reached ({limit} changes)")
    prediction, hit = classify(body.title + ". " + body.description, ws.id)
    c=Change(workspace_id=ws.id, **body.model_dump(), area=prediction["area"],priority=prediction["priority"],
             prediction=prediction,evidence=[{"label":label,"done":False} for label in prediction["checklist"]])
    db.add(c); db.flush()
    audit(db,ws,"change.created",c.id,model=prediction["model_version"],cache_hit=hit,area=c.area,priority=c.priority,actor=current.actor)
    db.commit()
    return row(c)

@app.post("/v1/changes/{cid}/review")
def review(cid:int, body:ReviewInput,current:Scope=Depends(permitted("review")),db:Session=Depends(get_db)):
    ws=current.ws
    c=owned(db,ws,cid)
    if (current.organization or ws.subject.startswith(("demo:guest-","account:"))) and db.scalar(select(func.count(Audit.id)).where(Audit.workspace_id==ws.id)) >= (500 if current.organization else 100):
        raise HTTPException(429,"Demo audit limit reached")
    if body.area not in {*AREAS, "Manual triage"}: raise HTTPException(422,"Unknown area")
    if body.area != c.area:
        if body.decision == "Evidence ready":
            raise HTTPException(409,"Save the corrected review function first; then review its new evidence checklist")
        c.evidence=[{"label":label,"done":False} for label in CHECKLISTS[body.area]]
        old=c.status
        c.status="In review"; c.area=body.area; c.reviewer_note=body.note; c.updated_at=utcnow()
        audit(db,ws,"change.area_corrected",c.id,previous_status=old,human_area=c.area,note=body.note,actor=current.actor)
        db.commit()
        return row(c)
    if any(i<0 or i>=len(c.evidence) for i in body.completed): raise HTTPException(422,"Unknown evidence item")
    if body.decision=="Evidence ready" and (len(set(body.completed))!=len(c.evidence) or body.area=="Manual triage"):
        raise HTTPException(409,"Complete the suggested evidence checklist and choose a review area first")
    old=c.status
    c.evidence=[{**e,"done":i in body.completed} for i,e in enumerate(c.evidence)]
    c.status=body.decision; c.area=body.area; c.reviewer_note=body.note; c.updated_at=utcnow()
    audit(db,ws,"change.reviewed",c.id,previous_status=old,status=c.status,human_area=c.area,note=body.note,actor=current.actor)
    db.commit()
    return row(c)

@app.get("/v1/audit")
def list_audit(current:Scope=Depends(permitted("audit")),db:Session=Depends(get_db)):
    ws=current.ws
    return [{"id":a.id,"change_id":a.change_id,"action":a.action,"detail":a.detail,"created_at":a.created_at}
            for a in db.scalars(select(Audit).where(Audit.workspace_id==ws.id).order_by(Audit.id.desc()).limit(100))]

@app.get("/v1/billing")
def billing(current:Scope=Depends(permitted("billing")),db:Session=Depends(get_db)):
    ws=current.ws
    invoices=db.scalars(select(Invoice).where(Invoice.workspace_id==ws.id).order_by(Invoice.id.desc())).all()
    return {"plan":ws.plan,"demo_only":True,"invoices":[{"id":i.id,"reference":i.reference,"amount_paise":i.amount_paise,
             "currency":i.currency,"status":i.status,"created_at":i.created_at} for i in invoices]}

@app.post("/v1/billing/demo-upgrade")
def upgrade(current:Scope=Depends(permitted("billing")),db:Session=Depends(get_db)):
    ws=current.ws
    if ws.plan=="demo-pro": return {"plan":ws.plan,"demo_only":True}
    ws.plan="demo-pro"
    db.add(Invoice(workspace_id=ws.id,reference="DEMO-PRO-001",amount_paise=499900,status="Simulated",currency="INR"))
    audit(db,ws,"billing.demo_upgrade",demo_only=True,actor=current.actor)
    try: db.commit()
    except IntegrityError: db.rollback()
    return {"plan":"demo-pro","demo_only":True}

@app.get("/v1/model")
def model_info(ws=Depends(workspace)):
    return json.loads((ARTIFACTS / "metrics.json").read_text())
