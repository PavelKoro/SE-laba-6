from pymongo.errors import DuplicateKeyError
from fastapi import APIRouter, HTTPException

from auth import create_access_token, hash_password, verify_password
from database import create_user, find_user_by_login, find_users_by_name_mask, get_user_with_password_by_login
from models import UserCreate, UserCreateAdmin, UserLogin
from rabbitmq import build_event, publish_event

router = APIRouter()


def register_user(user: UserCreate, role: str):
    existing_user = find_user_by_login(user.login)
    if existing_user:
        raise HTTPException(status_code=400, detail="Пользователь уже существует")

    try:
        created_user = create_user(
            login=user.login,
            first_name=user.first_name,
            last_name=user.last_name,
            email=user.email,
            password_hash=hash_password(user.password),
            role=role,
        )
    except DuplicateKeyError:
        raise HTTPException(status_code=400, detail="Пользователь с таким логином или email уже существует")

    event_type = "admin.created" if role == "admin" else "user.created"
    publish_event(
        build_event(
            event_type=event_type,
            actor={
                "user_id": created_user["id"],
                "email": created_user["email"],
                "role": created_user["role"],
            },
            payload={
                "user_id": created_user["id"],
                "login": created_user["login"],
                "first_name": created_user["first_name"],
                "last_name": created_user["last_name"],
                "email": created_user["email"],
                "role": created_user["role"],
            },
        )
    )

    return {"message": "Вы зарегистрированы"}


@router.post("/api/v1/user/create", tags=["Регистрация пользователя"])
def register_regular_user(user: UserCreate):
    return register_user(user, role="user")


@router.post("/api/v1/admin/create", tags=["Регистрация пользователя"])
def register_admin_user(user: UserCreateAdmin):
    return register_user(user, role="admin")


@router.post("/api/v1/login", tags=["Авторизация пользователя (получение токена)"])
def login_user(user: UserLogin):
    db_user = get_user_with_password_by_login(user.login)
    if not db_user or not verify_password(user.password, db_user["password_hash"]):
        raise HTTPException(status_code=401, detail="Неверные учетные данные")

    token = create_access_token(db_user["email"], db_user["role"], db_user["id"])
    publish_event(
        build_event(
            event_type="user.logged_in",
            actor={
                "user_id": db_user["id"],
                "email": db_user["email"],
                "role": db_user["role"],
            },
            payload={
                "user_id": db_user["id"],
                "login": db_user["login"],
                "email": db_user["email"],
                "role": db_user["role"],
            },
        )
    )
    return {"access_token": token, "token_type": "Bearer"}


@router.get("/api/v1/user/search/login", tags=["Пользователь"])
def search_user_by_login(login: str):
    db_user = find_user_by_login(login)
    if not db_user:
        raise HTTPException(status_code=404, detail="Пользователь не существует")
    return {"user": db_user}


@router.get("/api/v1/user/search/name", tags=["Пользователь"])
def search_users_by_name(mask: str):
    try:
        users = find_users_by_name_mask(mask)
    except ValueError as error:
        if str(error) == "EMPTY_MASK":
            raise HTTPException(status_code=400, detail="Маска поиска не должна быть пустой")
        raise
    return {"users": users}
