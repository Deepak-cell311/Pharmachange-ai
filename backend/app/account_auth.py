"""Local portfolio account authentication, with service-only API access.

Email addresses are identifiers but are not verified in this demonstration.
No customer, regulated or patient data should be stored by these demo accounts.
"""
import base64
import hashlib
import hmac
import os
import re
import secrets
import threading
import time
from typing import Annotated
from uuid import uuid4
from fastapi import HTTPException
from pydantic import BaseModel, StringConstraints
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from .db import Account

N, R, P = 32768, 8, 3
_HASH_SLOTS = threading.BoundedSemaphore(2)
_LIMIT_LOCK = threading.Lock()
_LOCAL_LIMITS = {}
_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

def hash_password(password, salt=None):
    salt = salt or secrets.token_bytes(16)
    if not _HASH_SLOTS.acquire(timeout=3):
        raise HTTPException(429, "Authentication busy. Try again shortly.")
    try:
        derived=hashlib.scrypt(password.encode("utf-8"),salt=salt,n=N,r=R,p=P,dklen=32,maxmem=64*1024*1024)
    finally:
        _HASH_SLOTS.release()
    return "scrypt$"+base64.urlsafe_b64encode(salt).decode()+"$"+base64.urlsafe_b64encode(derived).decode()

def verify_password(password, encoded):
    try:
        marker, salt_b64, derived = encoded.split("$")
        if marker != "scrypt": return False
        calculated = hash_password(password,base64.urlsafe_b64decode(salt_b64)).split("$")[-1]
        return hmac.compare_digest(calculated,derived)
    except (ValueError, TypeError):
        return False

# Unknown usernames receive the same expensive hash operation.
_DUMMY = hash_password("unusable-dummy-"+secrets.token_hex(24))

class LoginData(BaseModel):
    email: Annotated[str,StringConstraints(strip_whitespace=True,min_length=3,max_length=254)]
    password: Annotated[str,StringConstraints(min_length=1,max_length=128)]

class SignupData(LoginData):
    name: Annotated[str,StringConstraints(strip_whitespace=True,min_length=2,max_length=100)]

def normalized_email(value):
    email=value.casefold()
    if not _EMAIL.fullmatch(email):
        raise HTTPException(422,"Enter a valid email address.")
    return email

def throttle(cache, action, email):
    # Shared Redis counters in hosted deployment; bounded in-memory counters locally.
    now=int(time.time())
    bucket=now//600
    keys=[
        (f"auth:{action}:global:{bucket}",40 if action=="signup" else 200),
        (f"auth:{action}:{hashlib.sha256(email.encode()).hexdigest()}:{bucket}",5 if action=="signup" else 15)
    ]
    try:
        with cache.pipeline() as pipe:
            for key,_ in keys:
                pipe.incr(key)
                pipe.expire(key, 660, nx=True)
            result=pipe.execute()
        counts=result[::2]
    except Exception:
        if os.getenv("PUBLIC_DEMO_MODE")=="true":
            raise HTTPException(503,"Authentication temporarily unavailable.") from None
        with _LIMIT_LOCK:
            for key in list(_LOCAL_LIMITS):
                if not key.endswith(f":{bucket}"): _LOCAL_LIMITS.pop(key,None)
            counts=[]
            for key,_ in keys:
                _LOCAL_LIMITS[key]=_LOCAL_LIMITS.get(key,0)+1
                counts.append(_LOCAL_LIMITS[key])
    if any(count>limit for count,(_,limit) in zip(counts,keys)):
        raise HTTPException(429,"Too many authentication attempts. Try again later.")

def account_response(account):
    return {"id":account.id,"email":account.email,"name":account.name,"email_verified":False}

def register(db:Session,cache,body:SignupData):
    email=normalized_email(body.email)
    if len(body.password)<12 or len(body.password.encode("utf-8"))>512:
        raise HTTPException(422,"Choose a password with at least 12 characters.")
    throttle(cache,"signup",email)
    encoded = hash_password(body.password)
    account=Account(id=str(uuid4()),email=email,name=body.name,password_hash=encoded)
    db.add(account)
    try: db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409,"Unable to create this account. Try signing in or use another email.") from None
    return account_response(account)

def login(db:Session,cache,body:LoginData):
    email=normalized_email(body.email)
    throttle(cache,"login",email)
    account=db.scalar(select(Account).where(Account.email==email))
    valid=verify_password(body.password,account.password_hash if account else _DUMMY)
    if not account or not valid:
        raise HTTPException(401,"Invalid email or password.")
    return account_response(account)
