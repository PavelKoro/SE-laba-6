from pymongo.errors import DuplicateKeyError
from fastapi import APIRouter, Depends, HTTPException

from auth import get_current_user, is_admin
from database import (
    create_product,
    create_receipt_for_user,
    get_balances_for_user,
    get_product_by_name_for_user,
    get_receipt_history_for_user,
    write_off_product_for_user,
)
from models import ProductCreate, ReceiptCreate, WriteOffCreate
from rabbitmq import build_event, publish_event

router = APIRouter()


@router.get("/api/v1/user/hello", tags=["Проверка обычного пользователя"])
def user_hello(user: dict = Depends(get_current_user)):
    return {"message": f"Привет, {user['email']}! Это страница для пользователей."}


@router.get("/api/v1/admin/hello", tags=["Проверка администратора"])
def admin_hello(admin: dict = Depends(is_admin)):
    return {"message": f"Привет, {admin['email']}! Это страница для администраторов."}


@router.post("/api/v1/product/add", tags=["Товары"])
def add_product(product: ProductCreate, user: dict = Depends(get_current_user)):
    try:
        new_product = create_product(owner_id=user["id"], product_id=product.id, name=product.name)
    except DuplicateKeyError:
        raise HTTPException(status_code=400, detail="Товар с таким id или названием уже существует в вашем складе")
    except ValueError as error:
        if str(error) in {"OWNER_NOT_FOUND", "INVALID_OWNER_ID"}:
            raise HTTPException(status_code=400, detail="Пользователь из токена отсутствует в базе")
        raise

    publish_event(
        build_event(
            event_type="product.added",
            actor={
                "user_id": user["id"],
                "email": user["email"],
                "role": user["role"],
            },
            payload={
                "product_id": new_product["id"],
                "name": new_product["name"],
                "quantity": new_product["quantity"],
                "owner_id": user["id"],
            },
        )
    )

    return {
        "message": f"Товар {product.name} успешно добавлен на склад",
        "product": new_product,
    }


@router.get("/api/v1/product/search", tags=["Товары"])
def search_product_by_name(name: str, user: dict = Depends(get_current_user)):
    product = get_product_by_name_for_user(owner_id=user["id"], name=name)
    if not product:
        raise HTTPException(status_code=404, detail="Такого товара на вашем складе нет")
    return product


@router.get("/api/v1/product/balances", tags=["Товары"])
def get_product_balances(user: dict = Depends(get_current_user)):
    return get_balances_for_user(owner_id=user["id"])


@router.post("/api/v1/receipt/create", tags=["Поступления"])
def create_receipt(receipt: ReceiptCreate, user: dict = Depends(get_current_user)):
    if receipt.quantity < 1:
        raise HTTPException(status_code=400, detail="Значение количества товара должно быть строго больше 0")

    try:
        result = create_receipt_for_user(
            owner_id=user["id"],
            product_name=receipt.name,
            quantity=receipt.quantity,
        )
    except ValueError as error:
        if str(error) == "NOT_FOUND":
            raise HTTPException(status_code=404, detail="На вашем складе товара с таким названием нет")
        raise

    publish_event(
        build_event(
            event_type="product.receipt_created",
            actor={
                "user_id": user["id"],
                "email": user["email"],
                "role": user["role"],
            },
            payload={
                "product_name": receipt.name,
                "quantity": receipt.quantity,
                "current_quantity": result["current_quantity"],
                "owner_id": user["id"],
                "receipt": result["receipt"],
            },
        )
    )

    return {
        "message": f"Поступление товара {receipt.name} успешно создано",
        "receipt": result["receipt"],
        "current_quantity": result["current_quantity"],
    }


@router.get("/api/v1/receipt/history", tags=["Поступления"])
def get_receipt_history(user: dict = Depends(get_current_user)):
    return get_receipt_history_for_user(owner_id=user["id"])


@router.post("/api/v1/product/write_off", tags=["Товары"])
def write_off_product(write_off: WriteOffCreate, user: dict = Depends(get_current_user)):
    if write_off.quantity < 1:
        raise HTTPException(status_code=400, detail="Значение количества товара должно быть строго больше 0")

    try:
        result = write_off_product_for_user(
            owner_id=user["id"],
            product_name=write_off.name,
            quantity=write_off.quantity,
        )
    except ValueError as error:
        error_code = str(error)
        if error_code == "NOT_FOUND":
            raise HTTPException(status_code=404, detail="Такого товара нет на вашем складе")
        if error_code == "EMPTY_STOCK":
            raise HTTPException(status_code=400, detail="Товар закончился на складе")
        if error_code == "INSUFFICIENT_STOCK":
            raise HTTPException(status_code=400, detail="Недостаточно товара на складе для списания")
        raise

    publish_event(
        build_event(
            event_type="product.written_off",
            actor={
                "user_id": user["id"],
                "email": user["email"],
                "role": user["role"],
            },
            payload={
                "product_name": write_off.name,
                "written_off_quantity": result["written_off_quantity"],
                "current_quantity": result["current_quantity"],
                "owner_id": user["id"],
            },
        )
    )

    return {
        "message": f"Товар {write_off.name} успешно списан со склада",
        "written_off_quantity": result["written_off_quantity"],
        "current_quantity": result["current_quantity"],
    }
