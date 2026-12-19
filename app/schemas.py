# app/schemas.py
from pydantic import BaseModel, Field, ConfigDict, EmailStr, validator
from decimal import Decimal
from typing import Optional, Annotated,Dict,Any
from datetime import datetime
from fastapi import Form
import json

class CategoryCreate(BaseModel):
    """
    Модель для создания и обновления категории.
    Используется в POST и PUT запросах.
    """
    name: str = Field(min_length=3, max_length=50,description="Название категории (3-50 символов)")
    parent_id: int | None = Field(None, description="ID родительской категории, если есть")
class Category(BaseModel):
    """
    Модель для ответа с данными категории.
    Используется в GET-запросах.
    """
    id: int = Field(description="Уникальный идентификатор категории")
    name: str = Field(description="Название категории")
    parent_id: int | None = Field(None, description="ID родительской категории, если есть")
    is_active: bool = Field(description="Активность категории")

    model_config = ConfigDict(from_attributes=True)
class ProductCreate(BaseModel):
    """
    Модель для создания и обновления товара.
    Используется в POST и PUT запросах.
    """
    name: str = Field(min_length=3, max_length=100,
                      description="Название товара (3-100 символов)")
    description: str | None = Field(None, max_length=2500,
                                       description="Описание товара (до 500 символов)")
    price: Decimal = Field(gt=0, description="Цена товара (больше 0)", decimal_places=2)
    stock: int = Field(ge=0, description="Количество товара на складе (0 или больше)")
    category_id: int = Field(description="ID категории, к которой относится товар")
    specs: dict | None = Field(None, description="Характеристики товара")

    @classmethod
    def as_form(
            cls,
            name: Annotated[str, Form(...)],
            price: Annotated[Decimal, Form(...)],
            stock: Annotated[int, Form(...)],
            category_id: Annotated[int, Form(...)],
            description: Annotated[Optional[str], Form()] = None,
            specs: Annotated[Optional[str], Form()] = None,
    ) -> "ProductCreate":
        specs_dict = None
        if specs:
            # Сначала пробуем JSON формат
            try:
                specs_dict = json.loads(specs)
            except json.JSONDecodeError:
                pass
            # пробуем простой формат key=value
            if specs_dict is None:
                specs_dict = {}
                # Пробуем сначала по переносам строк
                lines = specs.strip().split('\n')
                if len(lines) <= 1:
                    # Если всего одна строка, разбиваем по двойным пробелам
                    lines = [s.strip() for s in specs.strip().split('  ') if s.strip()]
                for item in lines:
                    if '=' in item:
                        key, value = item.split('=', 1)
                        specs_dict[key.strip()] = value.strip()
            if not isinstance(specs_dict, dict):
                raise ValueError("specs must be a JSON object or key=value lines")
        return cls(
            name=name,
            description=description,
            price=price,
            stock=stock,
            category_id=category_id,
            specs=specs_dict,
        )

class Product(BaseModel):
    """
    Модель для ответа с данными товара.
    Используется в GET-запросах.
    """
    id: int = Field(description="Уникальный идентификатор товара")
    name: str = Field(description="Название товара")
    description: str | None = Field(None, description="Описание товара")
    price: Decimal = Field(description="Цена товара в рублях", gt=0, decimal_places=2)
    image_url: str | None = Field(None, description="URL изображения товара")
    stock: int = Field(description="Количество товара на складе")
    category_id: int = Field(description="ID категории")
    seller_id: int = Field(description="ID продавца")
    is_active: bool = Field(description="Активность товара")
    rating: Optional[float] = Field(default=0.0, description="Средний рейтинг")
    review_count: int = Field(default=0, description="Количество отзывов")
    specs: dict | None = Field(default=None, description="Характеристики товара")
    model_config = ConfigDict(from_attributes=True, extra='ignore')


class ProductList(BaseModel):
    """
    Список пагинации для товаров.
    """
    items: list[Product] = Field(description="Товары для текущей страницы")
    total: int = Field(ge=0, description="Общее количество товаров")
    page: int = Field(ge=1, description="Номер текущей страницы")
    page_size: int = Field(ge=1, description="Количество элементов на странице")

    model_config = ConfigDict(from_attributes=True)
class UserCreate(BaseModel):
    email: EmailStr = Field(description="Email пользователя")
    password: str = Field(min_length=8, max_length=128, description="Пароль (минимум 8 символов)")
    role: str = Field(default="buyer", pattern="^(buyer|seller|admin)$", description="Роль: 'buyer', 'seller' или 'admin'")

    @validator('password')
    def password_strength(cls, v):
        if not any(c.isupper() for c in v):
            raise ValueError('Пароль должен содержать хотя бы одну заглавную букву')
        if not any(c.islower() for c in v):
            raise ValueError('Пароль должен содержать хотя бы одну строчную букву')
        if not any(c.isdigit() for c in v):
            raise ValueError('Пароль должен содержать хотя бы одну цифру')
        return v


class UserUpdate(BaseModel):
    """Обновление профиля пользователя."""
    email: EmailStr | None = None
    password: str | None = Field(default=None, min_length=8)
    role: str | None = Field(default=None, pattern="^(buyer|seller)$")
    name: str | None = Field(default=None, max_length=100)
    phone: str | None = Field(default=None, max_length=30)
    city: str | None = Field(default=None, max_length=100)


class UserWithToken(BaseModel):
    """Ответ с данными пользователя и токеном."""
    id: int
    email: EmailStr
    is_active: bool
    role: str
    name: str | None = None
    phone: str | None = None
    city: str | None = None
    avatar_url: str | None = None


class User(BaseModel):
    id: int
    email: EmailStr
    is_active: bool
    role: str
    name: str | None = None
    phone: str | None = None
    city: str | None = None
    avatar_url: str | None = None
    model_config = ConfigDict(from_attributes=True)


class ReviewBase(BaseModel):
    """
    Базовая схема отзыва.
    """
    comment: Optional[str] = Field(
        None,
        description="Текст отзыва",
        max_length=1000
    )
    grade: int = Field(
        ...,
        ge=1,
        le=5,
        description="Оценка от 1 до 5"
    )


class ReviewCreate(ReviewBase):
    """
    Схема для создания нового отзыва.
    """
    product_id: int = Field(
        ...,
        description="ID товара, к которому относится отзыв"
    )


class ReviewUpdate(BaseModel):
    """
    Схема для обновления существующего отзыва.
    Все поля опциональные.
    """
    comment: Optional[str] = Field(
        None,
        description="Текст отзыва",
        max_length=1000
    )
    grade: Optional[int] = Field(
        None,
        ge=1,
        le=5,
        description="Оценка от 1 до 5"
    )
    is_active: Optional[bool] = Field(
        None,
        description="Статус активности (только для администратора)"
    )


class ReviewInDB(ReviewBase):
    """
    Схема для отображения отзыва из базы данных.
    """
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Уникальный идентификатор отзыва")
    user_id: int = Field(..., description="ID автора отзыва")
    product_id: int = Field(..., description="ID товара")
    comment_date: datetime = Field(..., description="Дата и время создания отзыва")
    is_active: bool = Field(..., description="Статус активности")
    user_name: str | None = Field(default=None, description="Имя автора отзыва")


class ReviewReplyBase(BaseModel):
    """
    Базовая схема ответа на отзыв.
    """
    comment: str = Field(
        ...,
        min_length=1,
        max_length=1000,
        description="Текст ответа"
    )


class ReviewReplyCreate(ReviewReplyBase):
    """
    Схема для создания ответа на отзыв.
    """
    review_id: int | None = Field(
        None,
        description="ID отзыва, на который отвечают (опционально, сверяется с путем)"
    )


class ReviewReplyInDB(ReviewReplyBase):
    """
    Схема для отображения ответа из базы данных.
    """
    model_config = ConfigDict(from_attributes=True)

    id: int = Field(..., description="Уникальный идентификатор ответа")
    review_id: int = Field(..., description="ID родительского отзыва")
    user_id: int = Field(..., description="ID автора ответа")
    comment_date: datetime = Field(..., description="Дата и время создания ответа")
    is_active: bool = Field(..., description="Статус активности")
    user_name: str | None = Field(default=None, description="Имя автора ответа")

class CartItemBase(BaseModel):
    product_id: int = Field(description="ID товара")
    quantity: int = Field(ge=1, description="Количество товара")
class CartItemCreate(CartItemBase):
    """Модель для добавления нового товара в корзину."""
    pass
class CartItemUpdate(BaseModel):
    """Модель для обновления количества товара в корзине."""
    quantity: int = Field(..., ge=1, description="Новое количество товара")
class CartItem(BaseModel):
    """Товар в корзине с данными продукта."""
    id: int = Field(..., description="ID позиции корзины")
    quantity: int = Field(..., ge=1, description="Количество товара")
    product: Product = Field(..., description="Информация о товаре")

    model_config = ConfigDict(from_attributes=True)

class Cart(BaseModel):
    """Полная информация о корзине пользователя."""
    user_id: int = Field(..., description="ID пользователя")
    items: list[CartItem] = Field(default_factory=list, description="Содержимое корзины")
    total_quantity: int = Field(..., ge=0, description="Общее количество товаров")
    total_price: Decimal = Field(..., ge=0, description="Общая стоимость товаров")
    model_config = ConfigDict(from_attributes=True)
class OrderItem(BaseModel):
    id: int = Field(..., description="ID позиции заказа")
    product_id: int = Field(..., description="ID товара")
    quantity: int = Field(..., ge=1, description="Количество")
    unit_price: Decimal = Field(..., ge=0, description="Цена за единицу на момент покупки")
    total_price: Decimal = Field(..., ge=0, description="Сумма по позиции")
    product: Product | None = Field(None, description="Полная информация о товаре")
    model_config = ConfigDict(from_attributes=True)
class Order(BaseModel):
    id: int = Field(..., description="ID заказа")
    user_id: int = Field(..., description="ID пользователя")
    status: str = Field(..., description="Текущий статус заказа")
    cancellation_reason: str | None = Field(None, description="Причина отмены")
    total_amount: Decimal = Field(..., ge=0, description="Общая стоимость")
    created_at: datetime = Field(..., description="Когда заказ был создан")
    updated_at: datetime = Field(..., description="Когда последний раз обновлялся")
    items: list[OrderItem] = Field(default_factory=list, description="Список позиций")

    model_config = ConfigDict(from_attributes=True)

class OrderList(BaseModel):
    items: list[Order] = Field(..., description="Заказы на текущей странице")
    total: int = Field(ge=0, description="Общее количество заказов")
    page: int = Field(ge=1, description="Текущая страница")
    page_size: int = Field(ge=1, description="Размер страницы")

    model_config = ConfigDict(from_attributes=True)

class OrderCheckoutResponse(BaseModel):
    """Ответ после создания заказа."""
    order: Order = Field(description="Созданный заказ")

    model_config = ConfigDict(from_attributes=True)

class OrderStatusResponse(BaseModel):
    """Ответ с текущим статусом заказа."""
    order_id: int = Field(description="ID заказа")
    status: str = Field(description="Текущий статус заказа")
    paid_at: datetime | None = Field(None, description="Дата и время оплаты, null если не оплачен")
    message: str = Field(description="Сообщение для пользователя в зависимости от статуса")