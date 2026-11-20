import os
import secrets
from fastapi import Header
from datetime import datetime, timezone

from fastapi import FastAPI, Depends, HTTPException, Header
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import SessionLocal, Base, engine
from models import User, FoodDonation, DonationRequest
from schemas import (
    UserRegister,
    UserResponse,
    UserLogin,
    UserStatusUpdate,
    AdminUserListItem,
    DonationCreate,
    DonationResponse,
    DonationStatusUpdate,
    DonationRequestCreate,
    DonationRequestResponse,
    DonationRequestDecision
)
from auth import hash_password, verify_password
from security import create_access_token, require_admin, get_current_user

Base.metadata.create_all(bind=engine)


app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "https://resto-feed.vercel.app"
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def check_approved_role(user, role):
    if user.status != "approved":
        raise HTTPException(
            status_code=403,
            detail="Your account is not approved"
        )

    if user.role != role:
        raise HTTPException(
            status_code=403,
            detail=f"Only {role} users can perform this action"
        )


# BASIC ROUTES

@app.get("/")
def home():
    return {
        "message": "Welcome to RestoFeed!",
        "status": "Backend is running"
    }


@app.get("/health")
def health_check():
    return {
        "status": "healthy",
        "application": "RestoFeed"
    }
@app.post("/setup-admin")
def setup_admin(
    data: dict,
    x_admin_setup_key: str = Header(...),
    db: Session = Depends(get_db)
):
    setup_key = os.getenv("ADMIN_SETUP_KEY")

    if not setup_key or not secrets.compare_digest(
        x_admin_setup_key, setup_key
    ):
        raise HTTPException(status_code=403, detail="Invalid setup key")

    full_name = data.get("full_name", "").strip()
    email = data.get("email", "").strip().lower()
    password = data.get("password", "")

    if not full_name or not email or len(password) < 8:
        raise HTTPException(status_code=400, detail="Invalid admin details")

    existing_admin = db.query(User).filter(User.role == "admin").first()

    if existing_admin:
        raise HTTPException(status_code=409, detail="Admin already exists")

    existing_user = db.query(User).filter(User.email == email).first()

    if existing_user:
        raise HTTPException(status_code=409, detail="Email already registered")

    admin = User(
        full_name=full_name,
        email=email,
        phone=None,
        password_hash=hash_password(password),
        role="admin",
        status="approved"
    )

    db.add(admin)
    db.commit()

    return {"message": "Admin account created successfully"}


# REGISTRATION

@app.post("/register", response_model=UserResponse, status_code=201)
def register_user(data: UserRegister, db: Session = Depends(get_db)):

    existing_user = db.query(User).filter(
        (User.email == str(data.email)) |
        (User.phone == data.phone)
    ).first()

    if existing_user:
        raise HTTPException(
            status_code=409,
            detail="Email or phone number already registered"
        )

    new_user = User(
        full_name=data.full_name,
        email=str(data.email),
        phone=data.phone,
        password_hash=hash_password(data.password),
        role=data.role,
        status="pending"
    )

    try:
        db.add(new_user)
        db.commit()
        db.refresh(new_user)
        return new_user

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail="Email or phone number already registered"
        )


# LOGIN

@app.post("/login")
def login_user(data: UserLogin, db: Session = Depends(get_db)):

    user = db.query(User).filter(
        User.email == str(data.email)
    ).first()

    if not user or not verify_password(
        data.password, user.password_hash
    ):
        raise HTTPException(
            status_code=401,
            detail="Invalid email or password"
        )

    if user.status != "approved":
        raise HTTPException(
            status_code=403,
            detail="Your account is pending admin approval"
        )

    access_token = create_access_token(
        user_id=user.id,
        role=user.role
    )

    return {
        "message": "Login successful",
        "access_token": access_token,
        "token_type": "bearer",
        "user_id": user.id,
        "full_name": user.full_name,
        "role": user.role
    }


# ADMIN ROUTES

@app.get(
    "/admin/pending-users",
    response_model=list[AdminUserListItem]
)
def get_pending_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    return db.query(User).filter(
        User.status == "pending",
        User.role != "admin"
    ).all()
@app.get("/admin/vendors")
def get_approved_vendors(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    vendors = db.query(User).filter(
        User.role == "vendor",
        User.status == "approved"
    ).all()

    return [
        {
            "id": vendor.id,
            "full_name": vendor.full_name,
            "email": vendor.email
        }
        for vendor in vendors
    ]


@app.patch("/admin/users/{user_id}/status")
def update_user_status(
    user_id: int,
    data: UserStatusUpdate,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    user = db.query(User).filter(
        User.id == user_id,
        User.role != "admin"
    ).first()

    if not user:
        raise HTTPException(
            status_code=404,
            detail="User not found"
        )

    user.status = data.status
    db.commit()
    db.refresh(user)

    return {
        "message": f"User {data.status} successfully",
        "user_id": user.id,
        "status": user.status
    }


# DONOR: CREATE FOOD DONATION

@app.post(
    "/donations",
    response_model=DonationResponse,
    status_code=201
)
def create_donation(
    data: DonationCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    check_approved_role(user, "donor")

    if data.available_until <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=400,
            detail="Availability time must be in the future"
        )

    donation = FoodDonation(
        donor_id=user.id,
        food_name=data.food_name,
        description=data.description,
        food_category=data.food_category,
        quantity=data.quantity,
        unit=data.unit,
        pickup_address=data.pickup_address,
        city=data.city,
        available_until=data.available_until,
        status="available"
    )

    db.add(donation)
    db.commit()
    db.refresh(donation)

    return donation


# VIEW DONATIONS

@app.get("/donations", response_model=list[DonationResponse])
def get_donations(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    if user.status != "approved":
        raise HTTPException(
            status_code=403,
            detail="Your account is not approved"
        )

    if user.role == "donor":
        return db.query(FoodDonation).filter(
            FoodDonation.donor_id == user.id
        ).all()

    if user.role == "ngo":
        return db.query(FoodDonation).filter(
            FoodDonation.status == "available",
            FoodDonation.available_until > datetime.now(timezone.utc)
        ).all()

    if user.role == "vendor":
        return db.query(FoodDonation).filter(
            FoodDonation.vendor_id == user.id
        ).all()

    if user.role == "admin":
        return db.query(FoodDonation).all()

    raise HTTPException(status_code=403, detail="Access denied")


# VIEW ONE DONATION

@app.get("/donations/{donation_id}", response_model=DonationResponse)
def get_donation(
    donation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    donation = db.query(FoodDonation).filter(
        FoodDonation.id == donation_id
    ).first()

    if not donation:
        raise HTTPException(status_code=404, detail="Donation not found")

    if user.status != "approved":
        raise HTTPException(status_code=403, detail="Account not approved")

    if user.role == "donor" and donation.donor_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    if user.role == "vendor" and donation.vendor_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    if user.role not in ["donor", "ngo", "vendor", "admin"]:
        raise HTTPException(status_code=403, detail="Access denied")

    return donation


# NGO: REQUEST A DONATION

@app.post(
    "/donations/{donation_id}/requests",
    response_model=DonationRequestResponse,
    status_code=201
)
def request_donation(
    donation_id: int,
    data: DonationRequestCreate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    check_approved_role(user, "ngo")

    donation = db.query(FoodDonation).filter(
        FoodDonation.id == donation_id
    ).first()

    if not donation:
        raise HTTPException(status_code=404, detail="Donation not found")

    if donation.status != "available":
        raise HTTPException(
            status_code=400,
            detail="This donation is no longer available"
        )

    if donation.available_until <= datetime.now(timezone.utc):
        raise HTTPException(
            status_code=400,
            detail="This donation has expired"
        )

    if data.quantity_requested > donation.quantity:
        raise HTTPException(
            status_code=400,
            detail="Requested quantity exceeds available quantity"
        )

    existing_request = db.query(DonationRequest).filter(
        DonationRequest.donation_id == donation_id,
        DonationRequest.ngo_id == user.id,
        DonationRequest.status == "pending"
    ).first()

    if existing_request:
        raise HTTPException(
            status_code=409,
            detail="You already have a pending request for this donation"
        )

    request = DonationRequest(
        donation_id=donation_id,
        ngo_id=user.id,
        quantity_requested=data.quantity_requested,
        message=data.message,
        status="pending"
    )

    db.add(request)
    db.commit()
    db.refresh(request)

    return request


# DONOR: VIEW REQUESTS FOR THEIR DONATIONS

@app.get(
    "/donations/{donation_id}/requests",
    response_model=list[DonationRequestResponse]
)
def get_donation_requests(
    donation_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    check_approved_role(user, "donor")

    donation = db.query(FoodDonation).filter(
        FoodDonation.id == donation_id,
        FoodDonation.donor_id == user.id
    ).first()

    if not donation:
        raise HTTPException(
            status_code=404,
            detail="Donation not found"
        )

    return db.query(DonationRequest).filter(
        DonationRequest.donation_id == donation_id
    ).all()


# DONOR: ACCEPT OR REJECT NGO REQUEST

@app.patch("/requests/{request_id}/decision")
def decide_request(
    request_id: int,
    data: DonationRequestDecision,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    check_approved_role(user, "donor")

    request = db.query(DonationRequest).filter(
        DonationRequest.id == request_id
    ).first()

    if not request:
        raise HTTPException(status_code=404, detail="Request not found")

    donation = db.query(FoodDonation).filter(
        FoodDonation.id == request.donation_id
    ).first()

    if not donation or donation.donor_id != user.id:
        raise HTTPException(status_code=403, detail="Access denied")

    if request.status != "pending":
        raise HTTPException(
            status_code=400,
            detail="This request has already been processed"
        )

    if data.status == "accepted":
        if donation.status != "available":
            raise HTTPException(
                status_code=400,
                detail="This donation is no longer available"
            )

        donation.status = "assigned"

        # Reject other pending requests for the same donation.
        other_requests = db.query(DonationRequest).filter(
            DonationRequest.donation_id == donation.id,
            DonationRequest.id != request.id,
            DonationRequest.status == "pending"
        ).all()

        for other in other_requests:
            other.status = "rejected"

    request.status = data.status

    db.commit()

    return {
        "message": f"Request {data.status} successfully",
        "request_id": request.id,
        "status": request.status
    }


# DONOR: ASSIGN A VENDOR TO AN ACCEPTED DONATION

@app.patch("/donations/{donation_id}/assign-vendor/{vendor_id}")
def assign_vendor(
    donation_id: int,
    vendor_id: int,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    check_approved_role(user, "donor")

    donation = db.query(FoodDonation).filter(
        FoodDonation.id == donation_id,
        FoodDonation.donor_id == user.id
    ).first()

    if not donation:
        raise HTTPException(status_code=404, detail="Donation not found")

    if donation.status != "assigned":
        raise HTTPException(
            status_code=400,
            detail="Accept an NGO request before assigning a vendor"
        )

    vendor = db.query(User).filter(
        User.id == vendor_id,
        User.role == "vendor",
        User.status == "approved"
    ).first()

    if not vendor:
        raise HTTPException(
            status_code=404,
            detail="Approved vendor not found"
        )

    donation.vendor_id = vendor.id
    db.commit()

    return {
        "message": "Vendor assigned successfully",
        "donation_id": donation.id,
        "vendor_id": vendor.id
    }


# VENDOR: UPDATE DELIVERY STATUS

@app.patch("/donations/{donation_id}/delivery-status")
def update_delivery_status(
    donation_id: int,
    data: DonationStatusUpdate,
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    check_approved_role(user, "vendor")

    donation = db.query(FoodDonation).filter(
        FoodDonation.id == donation_id,
        FoodDonation.vendor_id == user.id
    ).first()

    if not donation:
        raise HTTPException(
            status_code=404,
            detail="Assigned donation not found"
        )

    if donation.status not in ["assigned", "picked_up"]:
        raise HTTPException(
            status_code=400,
            detail="This donation cannot be updated at this stage"
        )

    if data.status == "picked_up" and donation.status != "assigned":
        raise HTTPException(
            status_code=400,
            detail="Donation must be assigned before pickup"
        )

    if data.status == "delivered" and donation.status != "picked_up":
        raise HTTPException(
            status_code=400,
            detail="Donation must be picked up before delivery"
        )

    donation.status = data.status
    db.commit()
    db.refresh(donation)

    return {
        "message": f"Donation marked as {data.status}",
        "donation_id": donation.id,
        "status": donation.status
    }