import base64
import json
import logging
from django.core.signing import BadSignature, SignatureExpired, TimestampSigner

logger = logging.getLogger(__name__)
signer = TimestampSigner(salt="magic-login")
MAX_AGE_SECONDS = 900  # 15 minutes


def create_login_token(user_id: int, next_url: str = "") -> str:
    raw = json.dumps({"u": user_id, "n": next_url}, separators=(",", ":")).encode(
        "utf-8"
    )
    encoded = base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")
    signed = signer.sign(encoded)
    return signed


def verify_login_token(token: str) -> tuple[int | None, str]:
    try:
        encoded = signer.unsign(token, max_age=MAX_AGE_SECONDS)
        padded = encoded + "=" * (-len(encoded) % 4)
        data = json.loads(
            base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        )
        return int(data["u"]), data.get("n") or ""
    except (
        BadSignature,
        SignatureExpired,
        ValueError,
        KeyError,
        TypeError,
        json.JSONDecodeError,
    ) as exc:
        logger.warning(
            "Magic login token verification failed: %s (%s)", type(exc).__name__, exc
        )
        return None, ""
