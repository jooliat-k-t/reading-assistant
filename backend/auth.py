"""Check who is calling: verify the Clerk token sent with each request."""
import logging
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

import config
from db import SessionLocal
from models import User
logger = logging.getLogger(__name__)

if not config.CLERK_ISSUER:
    raise RuntimeError("CLERK_ISSUER is missing. Add it to backend/.env (see .env.example).")

# Downloads Clerk's public keys when first needed, then remembers them for a while.
jwks_client = jwt.PyJWKClient(f"{config.CLERK_ISSUER}/.well-known/jwks.json")

# Reads the "Authorization: Bearer <token>" header. No header -> 401.
bearer = HTTPBearer()


def get_auth_id(
    credentials: Annotated[HTTPAuthorizationCredentials, Depends(bearer)],
) -> str:
    """Return the Clerk user id, or stop with 401 if the token is not valid."""
    token = credentials.credentials
    not_signed_in = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Please sign in again.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        key = jwks_client.get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token,
            key,
            algorithms=["RS256"],
            issuer=config.CLERK_ISSUER,
            leeway=5,  # allow clocks to differ by 5 seconds
            options={"require": ["exp", "iss", "sub"]},
        )
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Could not check your sign-in right now. Please try again.",
        )
    
    except jwt.PyJWTError as error:
        logger.warning("Token rejected: %s", error)
        raise not_signed_in

    azp = claims.get("azp")
    if azp is not None and azp not in config.CORS_ORIGINS:
        raise not_signed_in
    
    return claims["sub"]

def get_user_id(auth_id: Annotated[str, Depends(get_auth_id)]) -> int:
    """Return our own users.id for the caller, adding a row on their first visit."""
    find_user = select(User.id).where(User.auth_id == auth_id)

    with SessionLocal() as session:
        user_id = session.scalar(find_user)
        if user_id is None:
            session.execute(
                insert(User).values(auth_id=auth_id).on_conflict_do_nothing(index_elements=["auth_id"])
            )
            session.commit()
            user_id = session.scalars(find_user).one()
        return user_id