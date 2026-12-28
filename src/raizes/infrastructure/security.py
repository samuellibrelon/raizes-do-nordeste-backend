"""Adaptadores de Argon2id e JWT."""

from datetime import UTC, datetime, timedelta
from uuid import UUID

import jwt
from pwdlib import PasswordHash

from raizes.application.errors import AuthenticationRequired


class ArgonPasswords:
    def __init__(self) -> None:
        self._algorithm = PasswordHash.recommended()
        self._dummy_hash = self._algorithm.hash(
            "senha-sintetica-para-verificacao-uniforme"
        )

    def hash(self, password: str) -> str:
        return self._algorithm.hash(password)

    def verify(self, password: str, password_hash: str | None) -> bool:
        matched = self._algorithm.verify(password, password_hash or self._dummy_hash)
        return password_hash is not None and matched


class AccessTokens:
    _issuer = "raizes-do-nordeste"
    _audience = "raizes-api"
    _algorithm = "HS256"

    def __init__(self, secret: str, minutes: int) -> None:
        self._secret = secret
        self.lifetime = timedelta(minutes=minutes)

    def issue(self, principal_id: UUID) -> str:
        now = datetime.now(UTC)
        return jwt.encode(
            {
                "sub": str(principal_id),
                "iss": self._issuer,
                "aud": self._audience,
                "iat": now,
                "exp": now + self.lifetime,
            },
            self._secret,
            algorithm=self._algorithm,
        )

    def subject(self, token: str) -> UUID:
        try:
            claims = jwt.decode(
                token,
                self._secret,
                algorithms=[self._algorithm],
                audience=self._audience,
                issuer=self._issuer,
                options={"require": ["sub", "iss", "aud", "iat", "exp"]},
            )
            return UUID(claims["sub"])
        except (jwt.InvalidTokenError, ValueError) as exc:
            raise AuthenticationRequired from exc
