"""Falhas esperadas independentes da interface HTTP."""


class AuthenticationRequired(Exception):
    pass


class InvalidCredentials(Exception):
    pass


class PermissionDenied(Exception):
    pass


class AccountUnavailable(Exception):
    pass


class BusinessError(Exception):
    """Falha esperada com mensagem pública controlada pela aplicação."""

    def __init__(self, status: int, code: str, message: str):
        super().__init__(code)
        self.status = status
        self.code = code
        self.message = message


def not_found() -> BusinessError:
    return BusinessError(404, "RECURSO_NAO_ENCONTRADO", "Recurso não encontrado.")


def conflict(code: str, message: str) -> BusinessError:
    return BusinessError(409, code, message)
