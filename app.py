
import os
import secrets
import uuid
from datetime import datetime

from flask import (
    Flask, render_template, redirect, url_for,
    request, flash, send_from_directory
)
from flask_login import (
    LoginManager, login_user, logout_user,
    login_required, current_user
)
from sqlalchemy import or_
from werkzeug.security import check_password_hash
from werkzeug.utils import secure_filename

from config import Config
from models import (
    db, Admin, Shipment,
    ShipmentHistory, DeliveryRecord
)


# --------------------------------------------------
# APPLICATION CONFIGURATION
# --------------------------------------------------

app = Flask(__name__)
app.config.from_object(Config)

db.init_app(app)

UPLOAD_FOLDER = os.path.join(app.root_path, "uploads")
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

app.config["UPLOAD_FOLDER"] = UPLOAD_FOLDER

app.config["MAX_CONTENT_LENGTH"] = 5 * 1024 * 1024

ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg"}

STATUSES = [
    "Pending",
    "Picked Up",
    "In Transit",
    "Out for Delivery",
    "Delivered",
    "Cancelled"
]


# --------------------------------------------------
# LOGIN CONFIGURATION
# --------------------------------------------------

login_manager = LoginManager()
login_manager.init_app(app)

login_manager.login_view = "login"

login_manager.login_message = (
    "Please log in to access the admin dashboard."
)


@login_manager.user_loader
def load_user(user_id):

    return db.session.get(Admin, int(user_id))


# --------------------------------------------------
# PUBLIC HOMEPAGE
# --------------------------------------------------

@app.route("/")
def home():

    return render_template("home.html")


# --------------------------------------------------
# DATABASE CONNECTION TEST
# --------------------------------------------------

@app.route("/test-db")
def test_database():

    try:

        db.session.execute(db.text("SELECT 1"))

        return "Database connection successful!"

    except Exception as error:

        db.session.rollback()

        return f"Database connection failed: {error}", 500


# --------------------------------------------------
# ADMIN LOGIN
# --------------------------------------------------

@app.route("/login", methods=["GET", "POST"])
def login():

    if current_user.is_authenticated:

        return redirect(url_for("dashboard"))

    if request.method == "POST":

        username = request.form.get(
            "username", ""
        ).strip()

        password = request.form.get(
            "password", ""
        )

        admin = Admin.query.filter_by(
            username=username
        ).first()

        if admin and check_password_hash(
            admin.password_hash,
            password
        ):

            login_user(admin)

            return redirect(url_for("dashboard"))

        flash(
            "Invalid username or password.",
            "danger"
        )

    return render_template("login.html")


# --------------------------------------------------
# ADMIN DASHBOARD
# --------------------------------------------------

@app.route("/dashboard")
@login_required
def dashboard():

    total_shipments = Shipment.query.count()

    status_counts = {
        status: Shipment.query.filter_by(
            current_status=status
        ).count()
        for status in STATUSES
    }

    recent_shipments = Shipment.query.order_by(
        Shipment.created_at.desc()
    ).limit(5).all()

    return render_template(
        "dashboard.html",
        admin=current_user,
        total_shipments=total_shipments,
        status_counts=status_counts,
        recent_shipments=recent_shipments
    )


# --------------------------------------------------
# VIEW, SEARCH AND FILTER SHIPMENTS
# --------------------------------------------------

@app.route("/shipments")
@login_required
def shipments():

    search_query = request.args.get(
        "q", ""
    ).strip()

    selected_status = request.args.get(
        "status", ""
    ).strip()

    query = Shipment.query

    if search_query:

        search_pattern = f"%{search_query}%"

        query = query.filter(
            or_(
                Shipment.tracking_id.ilike(search_pattern),
                Shipment.sender_name.ilike(search_pattern),
                Shipment.receiver_name.ilike(search_pattern),
                Shipment.origin_address.ilike(search_pattern),
                Shipment.destination_address.ilike(search_pattern)
            )
        )

    if selected_status in STATUSES:

        query = query.filter_by(
            current_status=selected_status
        )

    else:

        selected_status = ""

    all_shipments = query.order_by(
        Shipment.created_at.desc()
    ).all()

    return render_template(
        "shipments.html",
        shipments=all_shipments,
        statuses=STATUSES,
        search_query=search_query,
        selected_status=selected_status
    )


# --------------------------------------------------
# REGISTER NEW SHIPMENT
# --------------------------------------------------

@app.route(
    "/shipments/register",
    methods=["GET", "POST"]
)
@login_required
def register_shipment():

    if request.method == "POST":

        sender_name = request.form.get(
            "sender_name", ""
        ).strip()

        sender_phone = request.form.get(
            "sender_phone", ""
        ).strip()

        receiver_name = request.form.get(
            "receiver_name", ""
        ).strip()

        receiver_phone = request.form.get(
            "receiver_phone", ""
        ).strip()

        origin_address = request.form.get(
            "origin_address", ""
        ).strip()

        destination_address = request.form.get(
            "destination_address", ""
        ).strip()

        if not all([
            sender_name,
            receiver_name,
            origin_address,
            destination_address
        ]):

            flash(
                "Please complete all required fields.",
                "danger"
            )

            return render_template(
                "register_shipment.html"
            )

        tracking_id = (
            "TF-" + secrets.token_hex(4).upper()
        )

        while Shipment.query.filter_by(
            tracking_id=tracking_id
        ).first():

            tracking_id = (
                "TF-" + secrets.token_hex(4).upper()
            )

        shipment = Shipment(
            tracking_id=tracking_id,
            sender_name=sender_name,
            sender_phone=sender_phone,
            receiver_name=receiver_name,
            receiver_phone=receiver_phone,
            origin_address=origin_address,
            destination_address=destination_address,
            current_status="Pending"
        )

        db.session.add(shipment)

        db.session.flush()

        history = ShipmentHistory(
            shipment_id=shipment.shipment_id,
            status="Pending",
            current_location=origin_address,
            description="Shipment registered successfully."
        )

        db.session.add(history)

        db.session.commit()

        flash(
            f"Shipment registered! Tracking ID: {tracking_id}",
            "success"
        )

        return redirect(url_for("shipments"))

    return render_template(
        "register_shipment.html"
    )


# --------------------------------------------------
# UPDATE SHIPMENT STATUS
# --------------------------------------------------

@app.route(
    "/shipments/<int:shipment_id>/update",
    methods=["GET", "POST"]
)
@login_required
def update_shipment(shipment_id):

    shipment = db.get_or_404(
        Shipment,
        shipment_id
    )

    if request.method == "POST":

        new_status = request.form.get("status")

        location = request.form.get(
            "current_location", ""
        ).strip()

        description = request.form.get(
            "description", ""
        ).strip()

        if new_status not in STATUSES:

            flash(
                "Please select a valid shipment status.",
                "danger"
            )

        elif not location:

            flash(
                "Please enter the current shipment location.",
                "danger"
            )

        else:

            shipment.current_status = new_status

            history = ShipmentHistory(
                shipment_id=shipment.shipment_id,
                status=new_status,
                current_location=location,
                description=description
            )

            db.session.add(history)

            db.session.commit()

            flash(
                "Shipment status updated successfully!",
                "success"
            )

            return redirect(
                url_for("shipments")
            )

    return render_template(
        "update_shipment.html",
        shipment=shipment,
        statuses=STATUSES
    )


# --------------------------------------------------
# RECORD DELIVERY AND UPLOAD PROOF
# --------------------------------------------------

@app.route(
    "/shipments/<int:shipment_id>/delivery",
    methods=["GET", "POST"]
)
@login_required
def record_delivery(shipment_id):

    shipment = db.get_or_404(
        Shipment,
        shipment_id
    )

    if request.method == "POST":

        remarks = request.form.get(
            "remarks", ""
        ).strip()

        proof_image = request.files.get(
            "proof_image"
        )

        if not proof_image or not proof_image.filename:

            flash(
                "Please upload a proof-of-delivery image.",
                "danger"
            )

            return render_template(
                "delivery_record.html",
                shipment=shipment
            )

        original_name = secure_filename(
            proof_image.filename
        )

        if "." not in original_name:

            flash(
                "Invalid image filename.",
                "danger"
            )

            return render_template(
                "delivery_record.html",
                shipment=shipment
            )

        extension = original_name.rsplit(
            ".", 1
        )[-1].lower()

        if extension not in ALLOWED_EXTENSIONS:

            flash(
                "Only PNG, JPG and JPEG images are allowed.",
                "danger"
            )

            return render_template(
                "delivery_record.html",
                shipment=shipment
            )

        filename = (
            f"{uuid.uuid4().hex}.{extension}"
        )

        filepath = os.path.join(
            app.config["UPLOAD_FOLDER"],
            filename
        )

        try:

            proof_image.save(filepath)

            delivery = DeliveryRecord.query.filter_by(
                shipment_id=shipment.shipment_id
            ).first()

            if delivery is None:

                delivery = DeliveryRecord(
                    shipment_id=shipment.shipment_id
                )

                db.session.add(delivery)

            delivery.delivery_date = datetime.utcnow()
            delivery.delivery_status = "Delivered"
            delivery.proof_image_key = filename
            delivery.remarks = remarks

            shipment.current_status = "Delivered"

            history = ShipmentHistory(
                shipment_id=shipment.shipment_id,
                status="Delivered",
                current_location=shipment.destination_address,
                description=(
                    remarks
                    or "Shipment delivered successfully."
                )
            )

            db.session.add(history)

            db.session.commit()

            flash(
                "Delivery record saved successfully!",
                "success"
            )

            return redirect(
                url_for("shipments")
            )

        except Exception:

            db.session.rollback()

            if os.path.exists(filepath):
                os.remove(filepath)

            flash(
                "Unable to save delivery record. Please try again.",
                "danger"
            )

    return render_template(
        "delivery_record.html",
        shipment=shipment
    )


# --------------------------------------------------
# VIEW UPLOADED DELIVERY PROOF
# --------------------------------------------------

@app.route("/uploads/<filename>")
@login_required
def uploaded_file(filename):

    return send_from_directory(
        app.config["UPLOAD_FOLDER"],
        filename
    )


# --------------------------------------------------
# PUBLIC CUSTOMER TRACKING
# --------------------------------------------------

@app.route("/track", methods=["GET"])
def track_shipment():

    tracking_id = request.args.get(
        "tracking_id", ""
    ).strip().upper()

    if not tracking_id:

        flash(
            "Please enter a tracking ID.",
            "warning"
        )

        return redirect(url_for("home"))

    shipment = Shipment.query.filter_by(
        tracking_id=tracking_id
    ).first()

    if not shipment:

        flash(
            "No shipment found with this tracking ID.",
            "danger"
        )

        return redirect(url_for("home"))

    history = ShipmentHistory.query.filter_by(
        shipment_id=shipment.shipment_id
    ).order_by(
        ShipmentHistory.updated_at.asc()
    ).all()

    return render_template(
        "track_result.html",
        shipment=shipment,
        history=history
    )


# --------------------------------------------------
# ADMIN LOGOUT
# --------------------------------------------------

@app.route("/logout")
@login_required
def logout():

    logout_user()

    return redirect(
        url_for("login")
    )


# --------------------------------------------------
# DATABASE TABLE CREATION
# --------------------------------------------------

with app.app_context():

    db.create_all()


# --------------------------------------------------
# RUN APPLICATION
# --------------------------------------------------

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=app.config["DEBUG"]
    )
