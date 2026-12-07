import httpx

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config.settings import settings
from app.core.encryption import decrypt_token
from app.models.gmail_integration import GmailIntegration


GOOGLE_TOKEN_URL = "https://oauth2.googleapis.com/token"


async def get_google_access_token(
    db: AsyncSession,
    user_id: int,
) -> str:

    # 1. Retrieve this user's Gmail integration.
    result = await db.execute(
        select(GmailIntegration).where(
            GmailIntegration.user_id == user_id
        )
    )

    integration = result.scalar_one_or_none()

    if not integration:
        raise ValueError("Gmail account is not connected.")

    # 2. Decrypt the stored refresh token.
    refresh_token = decrypt_token(
        integration.refresh_token_encrypted
    )

    # 3. Request a fresh access token from Google.
    payload = {
        "client_id": settings.GOOGLE_CLIENT_ID,
        "client_secret": settings.GOOGLE_CLIENT_SECRET,
        "refresh_token": refresh_token,
        "grant_type": "refresh_token",
    }

    async with httpx.AsyncClient(timeout=20.0) as client:
        response = await client.post(
            GOOGLE_TOKEN_URL,
            data=payload,
        )

    if response.is_error:
        raise ValueError(
            "Google rejected the refresh token. "
            "The user may need to reconnect Gmail."
        )

    token_data = response.json()

    access_token = token_data.get("access_token")

    if not access_token:
        raise ValueError(
            "Google did not return an access token."
        )

    return access_token