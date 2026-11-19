from pydantic import BaseModel, EmailStr, Field, ConfigDict
from typing import Literal
from datetime import datetime


class UserRegister(BaseModel):
    full_name: str = Field(min_length=2, max_length=100)
    email: EmailStr
    phone: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=8, max_length=128)
    role: Literal["donor", "ngo", "vendor"]


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    phone: str | None
    role: str
    status: str


class UserLogin(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)


class UserStatusUpdate(BaseModel):
    status: Literal["approved", "rejected"]


class AdminUserListItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str
    email: EmailStr
    phone: str | None
    role: str
    status: str


# FOOD DONATION SCHEMAS

class DonationCreate(BaseModel):
    food_name: str = Field(min_length=2, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    food_category: str = Field(min_length=2, max_length=50)
    quantity: float = Field(gt=0)
    unit: str = Field(min_length=1, max_length=30)
    pickup_address: str = Field(min_length=5, max_length=300)
    city: str = Field(min_length=2, max_length=100)
    available_until: datetime


class DonationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    donor_id: int
    vendor_id: int | None
    food_name: str
    description: str | None
    food_category: str
    quantity: float
    unit: str
    pickup_address: str
    city: str
    available_until: datetime
    status: str
    created_at: datetime


class DonationStatusUpdate(BaseModel):
    status: Literal["picked_up", "delivered"]


# NGO REQUEST SCHEMAS

class DonationRequestCreate(BaseModel):
    quantity_requested: float = Field(gt=0)
    message: str | None = Field(default=None, max_length=300)


class DonationRequestResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    donation_id: int
    ngo_id: int
    quantity_requested: float
    message: str | None
    status: str
    created_at: datetime


class DonationRequestDecision(BaseModel):
    status: Literal["accepted", "rejected"]