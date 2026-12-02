from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Request, Response
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

from dataflow.bootstrap.dependencies import Identity, SessionOnly
from dataflow.modules.identity.application import IssuedSession
from dataflow.modules.identity.contracts import SessionIdentity
from dataflow.platform.config import get_settings
from dataflow.platform.errors import ApplicationError

router = APIRouter(prefix="/api/v1/auth", tags=["Identity"])


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr = Field(max_length=254)
    password: str = Field(min_length=1, max_length=128)


class RegisterRequest(LoginRequest):
    name: str = Field(min_length=2, max_length=80, pattern=r"\S")
    password: str = Field(min_length=12, max_length=128)

    @field_validator("name", mode="before")
    @classmethod
    def trim_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: UUID
    email: str
    name: str


class SessionResponse(BaseModel):
    user: UserResponse
    csrf_token: str
    expires_at: datetime
    # Fase 35 (ADR-054): false mientras la cuenta no verifica su correo; sólo puede verificar,
    # pedir otro código o salir.
    email_verified: bool = True


class PasswordResetRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr = Field(max_length=254)


class PasswordResetConfirm(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: EmailStr = Field(max_length=254)
    code: str = Field(pattern=r"^\s*\d{6}\s*$")
    password: str = Field(min_length=12, max_length=128)


class VerifyEmailRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    code: str = Field(pattern=r"^\s*\d{6}\s*$")


def session_response(identity: SessionIdentity) -> SessionResponse:
    return SessionResponse(
        user=UserResponse.model_validate(identity.user),
        csrf_token=identity.csrf_token,
        expires_at=identity.expires_at,
        email_verified=identity.email_verified,
    )


def issue_cookie(response: Response, issued: IssuedSession) -> SessionResponse:
    settings = get_settings()
    response.set_cookie(
        settings.cookie_name,
        issued.token,
        max_age=settings.session_hours * 3600,
        path="/api/v1",
        httponly=True,
        secure=settings.cookie_secure,
        samesite="lax",
    )
    return session_response(issued.identity)


@router.post("/register", response_model=SessionResponse, status_code=201, operation_id="register")
def register(
    body: RegisterRequest, request: Request, response: Response, service: Identity
) -> SessionResponse:
    if not get_settings().registration_enabled:
        raise ApplicationError("REGISTRATION_DISABLED", "El registro no está habilitado.", 403)
    issued = service.authenticate(
        str(body.email),
        body.password,
        request.client.host if request.client else "unknown",
        body.name,
    )
    return issue_cookie(response, issued)


@router.post("/login", response_model=SessionResponse, operation_id="login")
def login(
    body: LoginRequest, request: Request, response: Response, service: Identity
) -> SessionResponse:
    issued = service.authenticate(
        str(body.email), body.password, request.client.host if request.client else "unknown"
    )
    return issue_cookie(response, issued)


@router.post("/password-reset", status_code=202, operation_id="requestPasswordReset")
def request_password_reset(
    body: PasswordResetRequest, request: Request, service: Identity
) -> Response:
    """Fase 36: envía un código para cambiar la contraseña. Responde igual exista o no la
    cuenta (no revela qué correos están registrados)."""
    service.request_password_reset(
        str(body.email), request.client.host if request.client else "unknown"
    )
    return Response(status_code=202)


@router.post(
    "/password-reset/confirm", response_model=SessionResponse, operation_id="confirmPasswordReset"
)
def confirm_password_reset(
    body: PasswordResetConfirm, request: Request, response: Response, service: Identity
) -> SessionResponse:
    """Fase 36: el código y la contraseña nueva. Cierra todas las sesiones de la cuenta y abre
    una nueva."""
    issued = service.reset_password(
        str(body.email),
        body.code.strip(),
        body.password,
        request.client.host if request.client else "unknown",
    )
    return issue_cookie(response, issued)


@router.get("/me", response_model=SessionResponse, operation_id="getSession")
def me(identity: SessionOnly) -> SessionResponse:
    return session_response(identity)


@router.post("/email-verification", response_model=SessionResponse, operation_id="verifyEmail")
def verify_email(
    body: VerifyEmailRequest, identity: SessionOnly, service: Identity
) -> SessionResponse:
    """Fase 35: el código de 6 dígitos enviado al correo. Caduca a los 15 min y admite 5
    intentos; un código correcto verifica la cuenta en esta y en sus otras sesiones."""
    return session_response(service.verify_email(identity, body.code.strip()))


@router.post("/email-verification/resend", status_code=204, operation_id="resendEmailVerification")
def resend_email_verification(identity: SessionOnly, service: Identity) -> Response:
    """Fase 35: envía un código nuevo (el anterior deja de valer), con una espera entre envíos."""
    service.send_code(identity.user)
    return Response(status_code=204)


@router.post("/logout", status_code=204, operation_id="logout")
def logout(identity: SessionOnly, service: Identity) -> Response:
    service.logout(identity)
    response = Response(status_code=204)
    response.delete_cookie(
        get_settings().cookie_name,
        path="/api/v1",
        httponly=True,
        secure=get_settings().cookie_secure,
        samesite="lax",
    )
    return response
