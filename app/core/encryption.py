
from cryptography.fernet import Fernet, InvalidToken

from app.config.settings import settings


fernet = Fernet(
    settings.TOKEN_ENCRYPTION_KEY.encode()
)


def encrypt_token(token: str) -> str:
    """Encrypt an OAuth token before database storage."""
    encrypted = fernet.encrypt(token.encode("utf-8"))
    return encrypted.decode("utf-8")


def decrypt_token(encrypted_token: str) -> str:
    """Decrypt a stored OAuth token when needed."""
    try:
        decrypted = fernet.decrypt(
            encrypted_token.encode("utf-8")
        )
        return decrypted.decode("utf-8")

    except InvalidToken as exc:
        raise ValueError(
            "Unable to decrypt OAuth token. Check the encryption key."
        ) from exc
