from functools import wraps
from typing import Optional

from flask import current_app, request, jsonify
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired

TOKEN_MAX_AGE_SECONDS = 60 * 60 * 8


def issue_lecturer_token() -> str:
    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"])
    return serializer.dumps({"role": "lecturer"})


def verify_lecturer_token(token: str) -> Optional[dict]:
    serializer = URLSafeTimedSerializer(current_app.config["SECRET_KEY"])
    try:
        payload = serializer.loads(token, max_age=TOKEN_MAX_AGE_SECONDS)
    except (BadSignature, SignatureExpired):
        return None
    return payload


def lecturer_required(view_func):
    @wraps(view_func)
    def wrapped(*args, **kwargs):
        auth_header = request.headers.get("Authorization", "")
        if not auth_header.startswith("Bearer "):
            return jsonify(error="Missing or malformed Authorization header"), 401

        token = auth_header.removeprefix("Bearer ").strip()
        payload = verify_lecturer_token(token)
        if payload is None or payload.get("role") != "lecturer":
            return jsonify(error="Invalid or expired token"), 401

        return view_func(*args, **kwargs)

    return wrapped