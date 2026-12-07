import hashlib
import secrets

from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.api.dependencies import get_current_user
from app.models.user import User
from app.models.oauth_state import OAuthState
from app.services.gmail_oauth import build_authorization_url


import httpx

from fastapi import HTTPException, Query
from sqlalchemy import select

from app.models.gmail_integration import GmailIntegration
from app.core.encryption import encrypt_token
from app.services.gmail_oauth import (
    exchange_code_for_tokens,
    get_google_user_info,
    GMAIL_SCOPES,
)

router = APIRouter(
    prefix="/integrations/gmail",
    tags=["Gmail Integration"],
)


@router.get("/connect")
async def connect_gmail(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # Generate a cryptographically secure random state.
    state = secrets.token_urlsafe(32)

    # Store only the SHA-256 hash in the database.
    state_hash = hashlib.sha256(
        state.encode("utf-8")
    ).hexdigest()

    # OAuth state expires after 10 minutes.
    oauth_state = OAuthState(
        state_hash=state_hash,
        user_id=current_user.id,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )

    db.add(oauth_state)
    await db.commit()

    # Generate Google's authorization URL.
    authorization_url = build_authorization_url(state)

    return {
        "authorization_url": authorization_url,
        "message": "Gmail authorization URL generated successfully",
    }

@router.get("/callback")
async def gmail_callback(
    code: str | None = Query(None),
    state: str = Query(...),
    error: str | None = Query(None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    # 1. Hash the state received from Google.
    state_hash = hashlib.sha256(
        state.encode("utf-8")
    ).hexdigest()

    # 2. Find and lock the corresponding OAuth state.
    result = await db.execute(
        select(OAuthState)
        .where(OAuthState.state_hash == state_hash)
        .with_for_update()
    )

    oauth_state = result.scalar_one_or_none()

    if not oauth_state:
        raise HTTPException(
            status_code=400,
            detail="Invalid OAuth state",
        )

    # 3. Verify ownership.
    if oauth_state.user_id != current_user.id:
        raise HTTPException(
            status_code=403,
            detail="OAuth state does not belong to this user",
        )

    # 4. Verify expiry and prevent replay.
    now = datetime.now(timezone.utc)

    if oauth_state.consumed_at is not None:
        raise HTTPException(
            status_code=400,
            detail="OAuth state has already been used",
        )

    if oauth_state.expires_at <= now:
        raise HTTPException(
            status_code=400,
            detail="OAuth state has expired. Please reconnect Gmail.",
        )

    # Consume state before making external requests.
    oauth_state.consumed_at = now
    await db.commit()

    if error:
        raise HTTPException(
            status_code=400,    
        detail="Google Gmail authorization was cancelled or denied.",
        )

    if not code:    
        raise HTTPException(
            status_code=400    ,
            detail="Google did not return an authorization code.        ",
    )

    try:
        # 5. Exchange authorization code for tokens.
        token_data = await exchange_code_for_tokens(code)

        # 6. Verify that Google granted the required Gmail scopes.
        granted_scopes = set(token_data.get("scope", "").split())

        required_scopes = {
            "https://www.googleapis.com/auth/gmail.readonly",
            "https://www.googleapis.com/auth/gmail.compose",
            "https://www.googleapis.com/auth/gmail.modify",
        }

        if not required_scopes.issubset(granted_scopes):
            raise HTTPException(
                status_code=403,
                detail="Required Gmail permissions were not granted",
            )

        # 7. Retrieve the Google account information.
        user_info = await get_google_user_info(
            token_data["access_token"]
        )

        # 8. Find an existing integration for this CRM user.
        result = await db.execute(
            select(GmailIntegration).where(
                GmailIntegration.user_id == current_user.id
            )
        )

        integration = result.scalar_one_or_none()

        refresh_token = token_data.get("refresh_token")

        if not refresh_token and not integration:
            raise HTTPException(
                status_code=400,
                detail=(
                    "Google did not return a refresh token. "
                    "Please restart Gmail authorization."
                ),
            )

        # 9. Save or update the Gmail integration.
        if integration:
            integration.email = user_info["email"]

            if refresh_token:
                integration.refresh_token_encrypted = encrypt_token(
                    refresh_token
                )

            integration.scopes = " ".join(sorted(granted_scopes))

        else:
            integration = GmailIntegration(
                user_id=current_user.id,
                email=user_info["email"],
                refresh_token_encrypted=encrypt_token(refresh_token),
                scopes=" ".join(sorted(granted_scopes)),
            )

            db.add(integration)

        await db.commit()

        return {
            "message": "Gmail connected successfully",
            "email": user_info["email"],
        }

    except HTTPException:
        await db.rollback()
        raise

    except (httpx.HTTPError, ValueError):
        await db.rollback()

        raise HTTPException(
            status_code=502,
            detail="Google authorization failed. Please try connecting again.",
        )