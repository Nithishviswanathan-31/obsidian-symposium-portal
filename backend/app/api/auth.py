"""Authentication routes. FastAPI is the only authentication authority."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.db.errors import FirestoreConfigurationError
from app.db.firestore import get_firestore_client
from app.models.auth import UserRole
from app.schemas.auth import (
    AuthResponse,
    LoginRequest,
    LogoutResponse,
    MeResponse,
    ParticipantProfileUpdateRequest,
    ParticipantResponse,
    PasswordResetConfirmRequest,
    PasswordResetRequest,
    PasswordResetResponse,
    RegisterRequest,
    UserResponse,
)
from app.services.auth import (
    AuthenticatedUser,
    AuthError,
    AuthService,
    DuplicateEmailError,
    InactiveUserError,
    InvalidCredentialsError,
    InvalidResetTokenError,
    InvalidSessionError,
    RateLimitError,
)

router = APIRouter(prefix="/api/v1/auth", tags=["authentication"])
COOKIE_NAME = "obsidian_access"


def get_auth_service(request: Request) -> AuthService:
    service = getattr(request.app.state, "auth_service", None)
    if service is None:
        try:
            settings = request.app.state.database._settings
            service = AuthService(get_firestore_client(settings), settings)
        except (FirestoreConfigurationError, AuthError):
            raise HTTPException(status_code=503, detail="Authentication is unavailable") from None
        request.app.state.auth_service = service
    return service


def _error(error: AuthError) -> HTTPException:
    if isinstance(error, RateLimitError):
        return HTTPException(status_code=429, detail="Too many authentication attempts")
    if isinstance(error, DuplicateEmailError):
        return HTTPException(status_code=409, detail="An account with this email already exists")
    if isinstance(error, (InvalidCredentialsError, InactiveUserError)):
        return HTTPException(status_code=401, detail="Invalid email or password")
    if isinstance(error, InvalidResetTokenError):
        return HTTPException(status_code=400, detail="Reset token is invalid or expired")
    return HTTPException(status_code=401, detail="Authentication failed")


def _user_response(service: AuthService, authenticated: AuthenticatedUser) -> UserResponse:
    return UserResponse.model_validate(service._public_user(authenticated.user))


def _participant_response(service: AuthService, user_id: str, participant) -> ParticipantResponse:
    user = service.get_user(user_id)
    data = participant.model_dump(exclude={"id", "schema_version", "version"})
    data["email"] = user.email if user else None
    data["full_name"] = user.full_name if user else None
    return ParticipantResponse.model_validate(data)


def _cookie_is_secure(request: Request) -> bool:
    forwarded_proto = request.headers.get("x-forwarded-proto", "").split(",", 1)[0].strip().lower()
    return forwarded_proto == "https" or request.url.scheme == "https"


def _set_access_cookie(response: Response, token: str, service: AuthService, request: Request) -> None:
    response.set_cookie(
        COOKIE_NAME, token, max_age=service.settings.access_token_ttl_minutes * 60,
        httponly=True, secure=True, samesite="none", path="/",
    )


def _clear_access_cookie(response: Response, service: AuthService, request: Request) -> None:
    response.delete_cookie(COOKIE_NAME, httponly=True, secure=True, samesite="none", path="/")


def _token_from_request(request: Request) -> str | None:
    authorization = request.headers.get("authorization", "")
    if authorization.startswith("Bearer "):
        return authorization[7:].strip() or None
    return request.cookies.get(COOKIE_NAME)


def get_authenticated_user(request: Request, service: Annotated[AuthService, Depends(get_auth_service)]) -> AuthenticatedUser:
    token = _token_from_request(request)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"})
    try:
        return service.authenticate(token)
    except InvalidSessionError:
        raise HTTPException(status_code=401, detail="Authentication required", headers={"WWW-Authenticate": "Bearer"}) from None


def require_authenticated_user(user: Annotated[AuthenticatedUser, Depends(get_authenticated_user)]) -> AuthenticatedUser:
    return user


def require_participant(user: Annotated[AuthenticatedUser, Depends(get_authenticated_user)]) -> AuthenticatedUser:
    if user.user.role != UserRole.PARTICIPANT:
        raise HTTPException(status_code=403, detail="Participant access required")
    return user


def require_judge(user: Annotated[AuthenticatedUser, Depends(get_authenticated_user)]) -> AuthenticatedUser:
    if user.user.role != UserRole.JUDGE:
        raise HTTPException(status_code=403, detail="Judge access required")
    return user


def require_admin(user: Annotated[AuthenticatedUser, Depends(get_authenticated_user)]) -> AuthenticatedUser:
    if user.user.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Admin access required")
    return user


def require_owner(user: AuthenticatedUser, owner_user_id: str) -> None:
    if user.user.id != owner_user_id:
        # Avoid telling a caller whether the other principal exists.
        raise HTTPException(status_code=404, detail="Resource not found")


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, response: Response, request: Request, service: Annotated[AuthService, Depends(get_auth_service)]) -> AuthResponse:
    try:
        user, token = service.register(
            email=str(payload.email), full_name=payload.full_name,
            password=payload.password.get_secret_value(),
            contact_phone=payload.contact_phone, whatsapp_number=payload.whatsapp_number,
            college=payload.college, department=payload.department, course=payload.course,
            student_id=payload.student_id, year_of_study=payload.year_of_study,
            semester=payload.semester,
        )
    except (AuthError, ValueError) as error:
        if isinstance(error, AuthError):
            raise _error(error) from None
        raise HTTPException(status_code=422, detail="Invalid registration data") from None
    _set_access_cookie(response, token, service, request)
    return AuthResponse(user=UserResponse.model_validate(user))


@router.post("/login", response_model=AuthResponse)
def login(payload: LoginRequest, response: Response, request: Request, service: Annotated[AuthService, Depends(get_auth_service)]) -> AuthResponse:
    try:
        user, token = service.login(
            email=str(payload.email), password=payload.password.get_secret_value(),
            user_agent=request.headers.get("user-agent"),
        )
    except (AuthError, ValueError) as error:
        if isinstance(error, AuthError):
            raise _error(error) from None
        raise HTTPException(status_code=401, detail="Invalid email or password") from None
    _set_access_cookie(response, token, service, request)
    return AuthResponse(user=UserResponse.model_validate(user))


@router.post("/logout", response_model=LogoutResponse)
def logout(response: Response, request: Request, user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)], service: Annotated[AuthService, Depends(get_auth_service)]) -> LogoutResponse:
    service.logout(user)
    _clear_access_cookie(response, service, request)
    return LogoutResponse()


@router.get("/me", response_model=MeResponse)
def me(user: Annotated[AuthenticatedUser, Depends(require_authenticated_user)], service: Annotated[AuthService, Depends(get_auth_service)]) -> MeResponse:
    return MeResponse(user=_user_response(service, user))


@router.get("/participant", response_model=ParticipantResponse)
def participant_profile(user: Annotated[AuthenticatedUser, Depends(require_participant)], service: Annotated[AuthService, Depends(get_auth_service)]) -> ParticipantResponse:
    participant = service.get_participant(user.user.id)
    if participant is None or participant.user_id != user.user.id:
        raise HTTPException(status_code=404, detail="Resource not found")
    return _participant_response(service, user.user.id, participant)


@router.patch("/participant", response_model=ParticipantResponse)
def update_participant_profile(
    payload: ParticipantProfileUpdateRequest,
    user: Annotated[AuthenticatedUser, Depends(require_participant)],
    service: Annotated[AuthService, Depends(get_auth_service)],
) -> ParticipantResponse:
    participant = service.update_participant(user.user.id, payload.model_dump())
    if participant is None:
        raise HTTPException(status_code=404, detail="Resource not found")
    return _participant_response(service, user.user.id, participant)


@router.post("/password-reset/request", response_model=PasswordResetResponse)
def password_reset_request(payload: PasswordResetRequest, service: Annotated[AuthService, Depends(get_auth_service)]) -> PasswordResetResponse:
    try:
        service.request_password_reset(email=str(payload.email))
    except (ValueError, RateLimitError) as error:
        if isinstance(error, RateLimitError):
            raise _error(error) from None
    return PasswordResetResponse()


@router.post("/password-reset/confirm", response_model=PasswordResetResponse)
def password_reset_confirm(payload: PasswordResetConfirmRequest, service: Annotated[AuthService, Depends(get_auth_service)]) -> PasswordResetResponse:
    try:
        service.confirm_password_reset(raw_token=payload.token, new_password=payload.new_password.get_secret_value())
    except (AuthError, ValueError) as error:
        if isinstance(error, AuthError):
            raise _error(error) from None
        raise HTTPException(status_code=400, detail="Reset token is invalid or expired") from None
    return PasswordResetResponse(message="Password reset completed.")
