from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException, status
from pymongo.errors import DuplicateKeyError

from app.database.mongodb import users_collection
from app.models.schemas import (
    TokenResponse,
    UserLoginRequest,
    UserProfileResponse,
    UserRegisterRequest,
    UserUpdateRequest,
)
from app.services.auth_service import (
    create_access_token,
    get_current_user,
    hash_password,
    serialize_user,
    verify_password,
)

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: UserRegisterRequest):
    """Register a new user with bcrypt password hashing and return a JWT token."""
    email_normalized = payload.email.strip().lower()
    now = datetime.now(timezone.utc)

    user_doc = {
        "full_name": payload.full_name.strip(),
        "email": email_normalized,
        "password_hash": hash_password(payload.password),
        "created_at": now,
    }

    try:
        result = users_collection().insert_one(user_doc)
    except DuplicateKeyError:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this email already exists.",
        )

    user_doc["_id"] = result.inserted_id
    user_id = str(result.inserted_id)
    token = create_access_token(user_id=user_id, email=email_normalized)

    return TokenResponse(
        access_token=token,
        user=UserProfileResponse(**serialize_user(user_doc)),
    )


@router.post("/login", response_model=TokenResponse)
def login(payload: UserLoginRequest):
    """Authenticate an existing user by email and password."""
    email_normalized = payload.email.strip().lower()
    user_doc = users_collection().find_one({"email": email_normalized})

    if not user_doc or not verify_password(payload.password, user_doc["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    user_id = str(user_doc["_id"])
    token = create_access_token(user_id=user_id, email=email_normalized)

    return TokenResponse(
        access_token=token,
        user=UserProfileResponse(**serialize_user(user_doc)),
    )


@router.get("/profile", response_model=UserProfileResponse)
def get_profile(current_user: dict = Depends(get_current_user)):
    """Return the authenticated user's profile."""
    return UserProfileResponse(**serialize_user(current_user))


@router.put("/profile", response_model=UserProfileResponse)
def update_profile(
    payload: UserUpdateRequest,
    current_user: dict = Depends(get_current_user),
):
    """Update the authenticated user's display name."""
    updates = {}
    if payload.full_name is not None:
        updates["full_name"] = payload.full_name.strip()

    if updates:
        users_collection().update_one({"_id": current_user["_id"]}, {"$set": updates})
        current_user.update(updates)

    return UserProfileResponse(**serialize_user(current_user))
