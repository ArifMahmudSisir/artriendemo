"""Accounts and cookie sessions. The DB stores only sha256(token); the raw token lives in the cookie."""
import hashlib
import secrets
from datetime import datetime, timedelta, timezone

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, Field, field_validator
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .config import settings
from .db import get_db
from .models import AuthSession, User

COOKIE_NAME = "atelier_session"
_hasher = PasswordHasher()
_DUMMY_HASH = _hasher.hash("dummy-password-for-timing")
BAD_LOGIN = "Email or password is incorrect"

router = APIRouter(prefix="/api/auth", tags=["auth"])


def hash_password(pw: str) -> str:
    return _hasher.hash(pw)


def verify_password(hash: str, pw: str) -> bool:
    try:
        return _hasher.verify(hash, pw)
    except (VerificationError, InvalidHashError):
        return False


def _hash_token(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _normalize_email(v: str) -> str:
    v = v.strip().lower()
    if "@" not in v or len(v) > 200:
        raise ValueError("Enter a valid email address")
    return v


class RegisterIn(BaseModel):
    email: str
    name: str = Field(min_length=1, max_length=120)
    password: str = Field(min_length=8, max_length=200)

    _email = field_validator("email")(_normalize_email)


class LoginIn(BaseModel):
    email: str
    password: str = Field(max_length=200)

    @field_validator("email")
    @classmethod
    def _lower(cls, v: str) -> str:
        return v.strip().lower()


class UserOut(BaseModel):
    id: int
    email: str
    name: str
    is_admin: bool


def _start_session(db: Session, response: Response, user: User) -> None:
    token = secrets.token_urlsafe(32)
    db.add(AuthSession(token_hash=_hash_token(token), user_id=user.id,
                       expires_at=datetime.now(timezone.utc) + timedelta(days=settings.session_ttl_days)))
    db.commit()
    response.set_cookie(COOKIE_NAME, token, max_age=settings.session_ttl_days * 86400, path="/",
                        httponly=True, samesite="lax", secure=settings.cookie_secure)


def optional_user(request: Request, db: Session = Depends(get_db)) -> User | None:
    token = request.cookies.get(COOKIE_NAME)
    if not token:
        return None
    sess = db.get(AuthSession, _hash_token(token))
    if sess is None or sess.expires_at <= datetime.now(timezone.utc):
        return None
    return db.get(User, sess.user_id)


def current_user(user: User | None = Depends(optional_user)) -> User:
    if user is None:
        raise HTTPException(401, "Log in to continue")
    return user


def require_admin(user: User = Depends(current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(403, "Admin only")
    return user


@router.post("/register", response_model=UserOut, status_code=201)
def register(body: RegisterIn, response: Response, db: Session = Depends(get_db)):
    if db.query(User).filter_by(email=body.email).first() is not None:
        raise HTTPException(409, "An account with this email already exists")
    user = User(email=body.email, name=body.name.strip(), password_hash=hash_password(body.password))
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account with this email already exists")
    _start_session(db, response, user)
    return user


@router.post("/login", response_model=UserOut)
def login(body: LoginIn, response: Response, db: Session = Depends(get_db)):
    user = db.query(User).filter_by(email=body.email).first()
    # Verify against a dummy hash for unknown emails so timing does not reveal which exist.
    ok = verify_password(user.password_hash if user else _DUMMY_HASH, body.password)
    if user is None or not ok:
        raise HTTPException(401, BAD_LOGIN)
    _start_session(db, response, user)
    return user


@router.post("/logout", status_code=204)
def logout(request: Request, db: Session = Depends(get_db)):
    token = request.cookies.get(COOKIE_NAME)
    if token:
        sess = db.get(AuthSession, _hash_token(token))
        if sess is not None:
            db.delete(sess)
            db.commit()
    resp = Response(status_code=204)
    resp.delete_cookie(COOKIE_NAME, path="/", httponly=True, samesite="lax", secure=settings.cookie_secure)
    return resp


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(current_user)):
    return user
