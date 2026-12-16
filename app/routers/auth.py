from fastapi import APIRouter, HTTPException, status

from app.auth import create_access_token
from app.config import settings
from app.schemas import LoginRequest, Token

router = APIRouter(prefix="/auth", tags=["Auth"])


def _get_configured_users() -> dict[str, dict[str, str]]:
    return {
        settings.CUSTOMER_USERNAME: {
            "password": settings.CUSTOMER_PASSWORD,
            "role": settings.CUSTOMER_ROLE,
        },
        settings.ADMIN_USERNAME: {
            "password": settings.ADMIN_PASSWORD,
            "role": settings.ADMIN_ROLE,
        },
    }


@router.post("/login", response_model=Token)
async def login(credentials: LoginRequest) -> Token:
    users = _get_configured_users()
    user = users.get(credentials.username)
    if not user or user["password"] != credentials.password:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
        )

    access_token = create_access_token(
        data={"sub": credentials.username, "role": user["role"]}
    )
    return Token(access_token=access_token)
