
from datetime import datetime, timezone

from fastapi import FastAPI, Depends, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from database import SessionLocal, Base, engine
from models import User, FoodDonation, DonationRequest, ActivityLog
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
    allow_origins=["https://resto-feed.vercel.app"],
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


def log_activity(
    db,
    actor_id,
    action,
    details=None,
    donation_id=None,
    request_id=None
):
    entry = ActivityLog(
        actor_id=actor_id,
        donation_id=donation_id,
        request_id=request_id,
        action=action,
        details=details
    )
    db.add(entry)


def require_approved_user(user):
    if user.status != "approved":
        raise HTTPException(
            status_code=403,
            detail="Your account is not approved"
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


# ADMIN: USER MANAGEMENT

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


@app.get("/admin/users")
def get_all_users(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    users = db.query(User).filter(
        User.role != "admin"
    ).order_by(User.created_at.desc()).all()

    return [
        {
            "id": u.id,
            "full_name": u.full_name,
            "email": u.email,
            "phone": u.phone,
            "role": u.role,
            "status": u.status,
            "created_at": u.created_at
        }
        for u in users
    ]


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
            "id": v.id,
            "full_name": v.full_name,
            "email": v.email
        }
        for v in vendors
    ]


# APPROVED VENDORS: DONOR DASHBOARD

@app.get("/vendors/approved")
def get_vendors_for_donor(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    check_approved_role(user, "donor")

    vendors = db.query(User).filter(
        User.role == "vendor",
        User.status == "approved"
    ).all()

    return [
        {
            "id": v.id,
            "full_name": v.full_name
        }
        for v in vendors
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

    log_activity(
        db,
        admin.id,
        "user_status_updated",
        f"User {user.id} status changed to {data.status}"
    )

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
    db.flush()

    log_activity(
        db,
        user.id,
        "donation_created",
        f"Donation created: {donation.food_name}",
        donation_id=donation.id
    )

    db.commit()
    db.refresh(donation)

    return donation


# VIEW DONATIONS

@app.get("/donations", response_model=list[DonationResponse])
def get_donations(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    require_approved_user(user)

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


# ADMIN: VIEW ALL DONATIONS

@app.get("/admin/donations")
def admin_get_donations(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    donations = db.query(FoodDonation).order_by(
        FoodDonation.created_at.desc()
    ).all()

    results = []

    for d in donations:
        donor = db.query(User).filter(User.id == d.donor_id).first()
        vendor = db.query(User).filter(User.id == d.vendor_id).first() if d.vendor_id else None

        results.append({
            "id": d.id,
            "food_name": d.food_name,
            "description": d.description,
            "food_category": d.food_category,
            "quantity": d.quantity,
            "unit": d.unit,
            "pickup_address": d.pickup_address,
            "city": d.city,
            "available_until": d.available_until,
            "status": d.status,
            "donor_id": d.donor_id,
            "donor_name": donor.full_name if donor else None,
            "vendor_id": d.vendor_id,
            "vendor_name": vendor.full_name if vendor else None,
            "created_at": d.created_at
        })

    return results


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

    require_approved_user(user)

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
    db.flush()

    log_activity(
        db,
        user.id,
        "request_created",
        f"NGO requested {request.quantity_requested} {donation.unit}",
        donation_id=donation.id,
        request_id=request.id
    )

    db.commit()
    db.refresh(request)

    return request


# NGO: VIEW THEIR OWN REQUESTS

@app.get("/ngo/requests")
def get_ngo_requests(
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user)
):
    check_approved_role(user, "ngo")

    requests = db.query(DonationRequest).filter(
        DonationRequest.ngo_id == user.id
    ).order_by(DonationRequest.created_at.desc()).all()

    results = []

    for r in requests:
        donation = db.query(FoodDonation).filter(
            FoodDonation.id == r.donation_id
        ).first()

        results.append({
            "id": r.id,
            "donation_id": r.donation_id,
            "food_name": donation.food_name if donation else None,
            "city": donation.city if donation else None,
            "quantity_requested": r.quantity_requested,
            "message": r.message,
            "status": r.status,
            "admin_action": r.admin_action,
            "admin_reason": r.admin_reason,
            "created_at": r.created_at
        })

    return results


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

        other_requests = db.query(DonationRequest).filter(
            DonationRequest.donation_id == donation.id,
            DonationRequest.id != request.id,
            DonationRequest.status == "pending"
        ).all()

        for other in other_requests:
            other.status = "rejected"

            log_activity(
                db,
                user.id,
                "request_rejected",
                "Another request was accepted for this donation",
                donation_id=donation.id,
                request_id=other.id
            )

    request.status = data.status

    log_activity(
        db,
        user.id,
        f"request_{data.status}",
        f"Donor {data.status} NGO request",
        donation_id=donation.id,
        request_id=request.id
    )

    db.commit()

    return {
        "message": f"Request {data.status} successfully",
        "request_id": request.id,
        "status": request.status
    }


# ADMIN: VIEW ALL REQUESTS

@app.get("/admin/requests")
def admin_get_requests(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    requests = db.query(DonationRequest).order_by(
        DonationRequest.created_at.desc()
    ).all()

    results = []

    for r in requests:
        donation = db.query(FoodDonation).filter(
            FoodDonation.id == r.donation_id
        ).first()

        ngo = db.query(User).filter(User.id == r.ngo_id).first()
        donor = db.query(User).filter(
            User.id == donation.donor_id
        ).first() if donation else None

        admin_user = db.query(User).filter(
            User.id == r.admin_id
        ).first() if r.admin_id else None

        results.append({
            "id": r.id,
            "donation_id": r.donation_id,
            "food_name": donation.food_name if donation else None,
            "donor_name": donor.full_name if donor else None,
            "ngo_id": r.ngo_id,
            "ngo_name": ngo.full_name if ngo else None,
            "quantity_requested": r.quantity_requested,
            "message": r.message,
            "status": r.status,
            "admin_action": r.admin_action,
            "admin_reason": r.admin_reason,
            "admin_id": r.admin_id,
            "admin_name": admin_user.full_name if admin_user else None,
            "admin_action_at": r.admin_action_at,
            "created_at": r.created_at
        })

    return results


# ADMIN: DECLINE AN ALREADY ACCEPTED REQUEST

@app.patch("/admin/requests/{request_id}/decline")
def admin_decline_request(
    request_id: int,
    data: dict,
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    reason = str(data.get("reason", "")).strip()

    if len(reason) < 3 or len(reason) > 500:
        raise HTTPException(
            status_code=400,
            detail="Please provide a reason between 3 and 500 characters"
        )

    request = db.query(DonationRequest).filter(
        DonationRequest.id == request_id
    ).first()

    if not request:
        raise HTTPException(status_code=404, detail="Request not found")

    if request.status != "accepted":
        raise HTTPException(
            status_code=400,
            detail="Only accepted requests can be declined by admin"
        )

    if request.admin_action == "declined":
        raise HTTPException(
            status_code=400,
            detail="This request has already been declined by admin"
        )

    donation = db.query(FoodDonation).filter(
        FoodDonation.id == request.donation_id
    ).first()

    if not donation:
        raise HTTPException(status_code=404, detail="Donation not found")

    if donation.status in ["picked_up", "delivered"]:
        raise HTTPException(
            status_code=400,
            detail="This donation has already entered delivery and cannot be declined"
        )

    request.admin_action = "declined"
    request.admin_reason = reason
    request.admin_id = admin.id
    request.admin_action_at = datetime.now(timezone.utc)

    donation.status = "cancelled"
    donation.vendor_id = None

    log_activity(
        db,
        admin.id,
        "admin_declined_accepted_request",
        reason,
        donation_id=donation.id,
        request_id=request.id
    )

    db.commit()
    db.refresh(request)

    return {
        "message": "Accepted request declined by admin",
        "request_id": request.id,
        "request_status": request.status,
        "admin_action": request.admin_action,
        "reason": request.admin_reason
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

    log_activity(
        db,
        user.id,
        "vendor_assigned",
        f"Vendor {vendor.full_name} assigned",
        donation_id=donation.id
    )

    db.commit()

    return {
        "message": "Vendor assigned successfully",
        "donation_id": donation.id,
        "vendor_id": vendor.id,
        "vendor_name": vendor.full_name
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

    log_activity(
        db,
        user.id,
        f"donation_{data.status}",
        f"Vendor updated donation to {data.status}",
        donation_id=donation.id
    )

    db.commit()
    db.refresh(donation)

    return {
        "message": f"Donation marked as {data.status}",
        "donation_id": donation.id,
        "status": donation.status
    }


# ADMIN: VIEW ACTIVITY HISTORY

@app.get("/admin/activity")
def get_activity_history(
    db: Session = Depends(get_db),
    admin: User = Depends(require_admin)
):
    activities = db.query(ActivityLog).order_by(
        ActivityLog.created_at.desc()
    ).limit(500).all()

    results = []

    for entry in activities:
        actor = db.query(User).filter(
            User.id == entry.actor_id
        ).first() if entry.actor_id else None

        results.append({
            "id": entry.id,
            "actor_id": entry.actor_id,
            "actor_name": actor.full_name if actor else "System",
            "action": entry.action,
            "details": entry.details,
            "donation_id": entry.donation_id,
            "request_id": entry.request_id,
            "created_at": entry.created_at
        })

    return results
