import base64
import hashlib
import hmac
import json
import os
import time
from contextlib import asynccontextmanager
from typing import Annotated, Literal
from fastapi import FastAPI, Depends, Header, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import redis
from .db import Base, engine, Workspace, Change, Audit, Invoice, get_db, utcnow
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

def workspace(claims=Depends(decode_identity), db: Session = Depends(get_db)):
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

def classify(description):
    model = app.state.predictor
    key = cache_key(description, model.version)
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
def create_change(body:ChangeInput, ws=Depends(workspace), db:Session=Depends(get_db)):
    if ws.subject.startswith(("demo:guest-","account:")) and db.scalar(select(func.count(Change.id)).where(Change.workspace_id==ws.id)) >= 10:
        raise HTTPException(429, "Guest demo workspace limit reached (10 changes)")
    prediction, hit = classify(body.title + ". " + body.description)
    c=Change(workspace_id=ws.id, **body.model_dump(), area=prediction["area"],priority=prediction["priority"],
             prediction=prediction,evidence=[{"label":label,"done":False} for label in prediction["checklist"]])
    db.add(c); db.flush()
    audit(db,ws,"change.created",c.id,model=prediction["model_version"],cache_hit=hit,area=c.area,priority=c.priority)
    db.commit()
    return row(c)

@app.post("/v1/changes/{cid}/review")
def review(cid:int, body:ReviewInput,ws=Depends(workspace),db:Session=Depends(get_db)):
    c=owned(db,ws,cid)
    if ws.subject.startswith(("demo:guest-","account:")) and db.scalar(select(func.count(Audit.id)).where(Audit.workspace_id==ws.id)) >= 100:
        raise HTTPException(429,"Guest demo audit limit reached")
    if body.area not in {*AREAS, "Manual triage"}: raise HTTPException(422,"Unknown area")
    if body.area != c.area:
        if body.decision == "Evidence ready":
            raise HTTPException(409,"Save the corrected review function first; then review its new evidence checklist")
        c.evidence=[{"label":label,"done":False} for label in CHECKLISTS[body.area]]
        old=c.status
        c.status="In review"; c.area=body.area; c.reviewer_note=body.note; c.updated_at=utcnow()
        audit(db,ws,"change.area_corrected",c.id,previous_status=old,human_area=c.area,note=body.note)
        db.commit()
        return row(c)
    if any(i<0 or i>=len(c.evidence) for i in body.completed): raise HTTPException(422,"Unknown evidence item")
    if body.decision=="Evidence ready" and (len(set(body.completed))!=len(c.evidence) or body.area=="Manual triage"):
        raise HTTPException(409,"Complete the suggested evidence checklist and choose a review area first")
    old=c.status
    c.evidence=[{**e,"done":i in body.completed} for i,e in enumerate(c.evidence)]
    c.status=body.decision; c.area=body.area; c.reviewer_note=body.note; c.updated_at=utcnow()
    audit(db,ws,"change.reviewed",c.id,previous_status=old,status=c.status,human_area=c.area,note=body.note)
    db.commit()
    return row(c)

@app.get("/v1/audit")
def list_audit(ws=Depends(workspace),db:Session=Depends(get_db)):
    return [{"id":a.id,"change_id":a.change_id,"action":a.action,"detail":a.detail,"created_at":a.created_at}
            for a in db.scalars(select(Audit).where(Audit.workspace_id==ws.id).order_by(Audit.id.desc()).limit(100))]

@app.get("/v1/billing")
def billing(ws=Depends(workspace),db:Session=Depends(get_db)):
    invoices=db.scalars(select(Invoice).where(Invoice.workspace_id==ws.id).order_by(Invoice.id.desc())).all()
    return {"plan":ws.plan,"demo_only":True,"invoices":[{"id":i.id,"reference":i.reference,"amount_paise":i.amount_paise,
             "currency":i.currency,"status":i.status,"created_at":i.created_at} for i in invoices]}

@app.post("/v1/billing/demo-upgrade")
def upgrade(ws=Depends(workspace),db:Session=Depends(get_db)):
    if ws.plan=="demo-pro": return {"plan":ws.plan,"demo_only":True}
    ws.plan="demo-pro"
    db.add(Invoice(workspace_id=ws.id,reference="DEMO-PRO-001",amount_paise=499900,status="Simulated",currency="INR"))
    audit(db,ws,"billing.demo_upgrade",demo_only=True)
    try: db.commit()
    except IntegrityError: db.rollback()
    return {"plan":"demo-pro","demo_only":True}

@app.get("/v1/model")
def model_info(ws=Depends(workspace)):
    return json.loads((ARTIFACTS / "metrics.json").read_text())
