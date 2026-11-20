
from sqlalchemy import (
    Column, Integer, String, DateTime, Float,
    ForeignKey, CheckConstraint, func
)
from database import Base


class User(Base):
    __tablename__ = "users"

    __table_args__ = (
        CheckConstraint(
            "role IN ('donor', 'ngo', 'vendor', 'admin')",
            name="valid_user_role"
        ),
        CheckConstraint(
            "status IN ('pending', 'approved', 'rejected')",
            name="valid_user_status"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(100), nullable=False)
    email = Column(String(255), unique=True, nullable=False, index=True)
    phone = Column(String(20), unique=True, nullable=True)
    password_hash = Column(String(255), nullable=False)
    role = Column(String(20), nullable=False)
    status = Column(String(20), nullable=False, default="pending")

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class FoodDonation(Base):
    __tablename__ = "food_donations"

    __table_args__ = (
        CheckConstraint(
            "status IN ('available', 'assigned', 'picked_up', "
            "'delivered', 'cancelled')",
            name="valid_donation_status"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    donor_id = Column(
        Integer, ForeignKey("users.id"), nullable=False, index=True
    )

    vendor_id = Column(
        Integer, ForeignKey("users.id"), nullable=True
    )

    food_name = Column(String(120), nullable=False)
    description = Column(String(500), nullable=True)
    food_category = Column(String(50), nullable=False)
    quantity = Column(Float, nullable=False)
    unit = Column(String(30), nullable=False)

    pickup_address = Column(String(300), nullable=False)
    city = Column(String(100), nullable=False)

    available_until = Column(DateTime(timezone=True), nullable=False)

    status = Column(
        String(20),
        nullable=False,
        default="available"
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class DonationRequest(Base):
    __tablename__ = "donation_requests"

    __table_args__ = (
        CheckConstraint(
            "status IN ('pending', 'accepted', 'rejected')",
            name="valid_request_status"
        ),
    )

    id = Column(Integer, primary_key=True, index=True)

    donation_id = Column(
        Integer,
        ForeignKey("food_donations.id"),
        nullable=False,
        index=True
    )

    ngo_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=False,
        index=True
    )

    quantity_requested = Column(Float, nullable=False)
    message = Column(String(300), nullable=True)

    status = Column(
        String(20),
        nullable=False,
        default="pending"
    )

    # Admin review information
    admin_action = Column(String(20), nullable=True)
    admin_reason = Column(String(500), nullable=True)

    admin_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True
    )

    admin_action_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )


class ActivityLog(Base):
    __tablename__ = "activity_logs"

    id = Column(Integer, primary_key=True, index=True)

    actor_id = Column(
        Integer,
        ForeignKey("users.id"),
        nullable=True
    )

    donation_id = Column(
        Integer,
        ForeignKey("food_donations.id"),
        nullable=True
    )

    request_id = Column(
        Integer,
        ForeignKey("donation_requests.id"),
        nullable=True
    )

    action = Column(String(50), nullable=False)
    details = Column(String(500), nullable=True)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
