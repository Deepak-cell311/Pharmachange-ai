import base64
import hashlib
import hmac
import json
import os
import secrets
from datetime import timedelta, timezone
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass
from uuid import uuid4
from typing import Annotated, Literal
from fastapi import FastAPI, Depends, Header, HTTPException
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select, func, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
import redis
from .db import engine, Workspace, Organization, Membership, Invitation, Change, Audit, Invoice, get_db, utcnow
from .ml import Predictor, AREAS, CHECKLISTS, cache_key, ARTIFACTS
from .account_auth import SignupData, LoginData, register, login
from .migrations import migrate, current_revision

SECRET = os.getenv("SERVICE_SECRET", "")
if len(SECRET) < 32:
    raise RuntimeError("Set SERVICE_SECRET to at least 32 random characters")
CACHE = redis.Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"), socket_timeout=.6, socket_connect_timeout=.6, decode_responses=True)

@asynccontextmanager
async def lifespan(app):
    migrate()  # fail startup on unknown/drifted schema; additive revisions only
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

# Team-management changes serialize on the organization row. A no-op UPDATE
# obtains a write lock in PostgreSQL and SQLite; authorization is re-read
# after obtaining it, so stale role checks cannot authorize a team mutation.
TeamRole = Literal["admin","requester","reviewer","approver","auditor"]
Recipient = Annotated[str, StringConstraints(strip_whitespace=True,min_length=9,max_length=255)]
class InviteInput(BaseModel):
    recipient: Recipient
    role: TeamRole
class AcceptInvite(BaseModel):
    token: Annotated[str, StringConstraints(strip_whitespace=True,min_length=43,max_length=43,pattern=r"^[A-Za-z0-9_-]+$")]
class MembershipInput(BaseModel):
    recipient: Recipient
    role: TeamRole | None = None
class RevokeInvite(BaseModel):
    id: int = Field(gt=0)

def lock_organization(db, org_id):
    locked=db.execute(update(Organization).where(Organization.workspace_id==org_id)
                      .values(created_by=Organization.created_by)).rowcount
    if not locked: raise HTTPException(404,"Organization not found")

def team_admin(claims,db,lock=False):
    allow_organization(claims)
    org_id=claims.get("organization")
    if org_id is None: raise HTTPException(400,"Select an organization first")
    member=db.get(Membership,(org_id,claims["sub"]))
    if not member: raise HTTPException(404,"Organization not found")
    if member.role!="admin": raise HTTPException(403,"Organization admin required")
    if lock:
        lock_organization(db,org_id)
        member=db.get(Membership,(org_id,claims["sub"]),populate_existing=True)
        if not member: raise HTTPException(404,"Organization not found")
        if member.role!="admin": raise HTTPException(403,"Organization admin required")
    return db.get(Workspace,org_id)

def valid_recipient(subject):
    return subject.startswith(("account:","google:")) and len(subject.split(":",1)[1])>0

def invite_public(inv,now):
    expiry=inv.expires_at
    if expiry.tzinfo is None: expiry=expiry.replace(tzinfo=timezone.utc)
    state="accepted" if inv.consumed_at else "revoked" if inv.revoked_at else "expired" if expiry<=now else "pending"
    return {"id":inv.id,"recipient":inv.recipient,"role":inv.role,"expires_at":expiry,"state":state}

@app.get("/v1/team/identity")
def team_identity(claims=Depends(decode_identity)):
    allow_organization(claims)
    return {"recipient":claims["sub"]}

@app.get("/v1/team")
def team_list(claims=Depends(decode_identity),db:Session=Depends(get_db)):
    ws=team_admin(claims,db)
    members=db.scalars(select(Membership).where(Membership.workspace_id==ws.id).order_by(Membership.created_at)).all()
    invites=db.scalars(select(Invitation).where(Invitation.workspace_id==ws.id).order_by(Invitation.id.desc()).limit(100)).all()
    return {"members":[{"recipient":m.subject,"role":m.role,"self":m.subject==claims["sub"]} for m in members],
            "invitations":[invite_public(i,utcnow()) for i in invites]}

@app.post("/v1/team/invite",status_code=201)
def issue_invite(body:InviteInput,claims=Depends(decode_identity),db:Session=Depends(get_db)):
    ws=team_admin(claims,db,lock=True)
    now=utcnow()
    if not valid_recipient(body.recipient): raise HTTPException(422,"Use a persistent account reference")
    if db.get(Membership,(ws.id,body.recipient)): raise HTTPException(409,"Account already belongs to this organization")
    pending=list(db.scalars(select(Invitation).where(Invitation.workspace_id==ws.id,Invitation.consumed_at.is_(None),
                                                Invitation.revoked_at.is_(None),Invitation.expires_at>now)))
    if len(pending)>=20 or db.scalar(select(func.count(Invitation.id)).where(Invitation.workspace_id==ws.id))>=100:
        raise HTTPException(429,"Demo invitation limit reached")
    if any(i.recipient==body.recipient for i in pending): raise HTTPException(409,"Revoke the existing invitation first")
    token=secrets.token_urlsafe(32)
    inv=Invitation(workspace_id=ws.id,recipient=body.recipient,role=body.role,issued_by=claims["sub"],
                   token_hash=hashlib.sha256(token.encode()).hexdigest(),expires_at=now+timedelta(hours=24))
    db.add(inv);db.flush()
    audit(db,ws,"membership.invited",actor=claims["sub"],recipient=body.recipient,role=body.role,invitation_id=inv.id)
    db.commit()
    return {**invite_public(inv,now),"token":token}

@app.post("/v1/team/accept")
def accept_invite(body:AcceptInvite,claims=Depends(decode_identity),db:Session=Depends(get_db)):
    allow_organization(claims)
    if claims.get("organization") is not None: raise HTTPException(400,"Accept from personal workspace")
    token_hash=hashlib.sha256(body.token.encode()).hexdigest()
    inv=db.scalar(select(Invitation).where(Invitation.token_hash==token_hash))
    generic="Invitation invalid or unavailable"
    if not inv or inv.recipient!=claims["sub"]: raise HTTPException(404,generic)
    lock_organization(db,inv.workspace_id)
    inv=db.get(Invitation,inv.id,populate_existing=True)
    now=utcnow()
    if not inv or inv.recipient!=claims["sub"] or invite_public(inv,now)["state"]!="pending":
        raise HTTPException(404,generic)
    issuer=db.get(Membership,(inv.workspace_id,inv.issued_by),populate_existing=True)
    if not issuer or issuer.role!="admin": raise HTTPException(404,generic)
    if db.get(Membership,(inv.workspace_id,claims["sub"])): raise HTTPException(409,"Account already belongs to this organization")
    if db.scalar(select(func.count(Membership.subject)).where(Membership.workspace_id==inv.workspace_id))>=20:
        raise HTTPException(429,"Demo member limit reached")
    ws=db.get(Workspace,inv.workspace_id)
    db.add(Membership(workspace_id=ws.id,subject=claims["sub"],role=inv.role))
    inv.consumed_at=now
    audit(db,ws,"membership.accepted",actor=claims["sub"],recipient=claims["sub"],previous_role=None,role=inv.role,invitation_id=inv.id)
    db.commit()
    return {"id":ws.id,"name":ws.name,"role":inv.role}

@app.post("/v1/team/revoke-invite")
def revoke_invite(body:RevokeInvite,claims=Depends(decode_identity),db:Session=Depends(get_db)):
    ws=team_admin(claims,db,lock=True)
    inv=db.get(Invitation,body.id)
    if not inv or inv.workspace_id!=ws.id or invite_public(inv,utcnow())["state"]!="pending":
        raise HTTPException(404,"Invitation not found")
    inv.revoked_at=utcnow()
    audit(db,ws,"membership.invite_revoked",actor=claims["sub"],recipient=inv.recipient,invitation_id=inv.id)
    db.commit()
    return {"ok":True}

@app.post("/v1/team/member")
def change_member(body:MembershipInput,claims=Depends(decode_identity),db:Session=Depends(get_db)):
    ws=team_admin(claims,db,lock=True)
    target=db.get(Membership,(ws.id,body.recipient),populate_existing=True)
    if not target: raise HTTPException(404,"Member not found")
    if body.recipient==claims["sub"]: raise HTTPException(409,"Ask another administrator to change your membership")
    old=target.role
    if old==body.role: return {"ok":True}
    if old=="admin" and db.scalar(select(func.count(Membership.subject)).where(Membership.workspace_id==ws.id,Membership.role=="admin"))<=1:
        raise HTTPException(409,"The last administrator cannot be removed")
    if body.role is None: db.delete(target)
    else: target.role=body.role
    # Outstanding invitations issued by a demoted/revoked administrator
    # are permanently revoked; re-granting admin cannot resurrect tokens.
    if old=="admin" and body.role!="admin":
        db.execute(update(Invitation).where(Invitation.workspace_id==ws.id,Invitation.issued_by==body.recipient,
                   Invitation.consumed_at.is_(None),Invitation.revoked_at.is_(None)).values(revoked_at=utcnow()))
    audit(db,ws,"membership.revoked" if body.role is None else "membership.role_changed",
          actor=claims["sub"],recipient=body.recipient,previous_role=old,role=body.role)
    db.commit()
    return {"ok":True}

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
    return {"status":"ok","model":app.state.predictor.version,"cache":cache,"database":True,"schema_version":current_revision()}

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
