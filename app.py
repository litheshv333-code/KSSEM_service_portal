import os, io, csv, ipaddress, base64, uuid
from datetime import datetime
from flask import Flask, request, jsonify, send_from_directory, Response, render_template, redirect, url_for
from flask_cors import CORS
from werkzeug.utils import secure_filename

import config
from models import db, Complaint
import pandas as pd

# app init
app = Flask(__name__, template_folder="templates", static_folder="static")
app.config['SQLALCHEMY_DATABASE_URI'] = config.DATABASE_URI
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['UPLOAD_FOLDER'] = config.UPLOAD_FOLDER
app.config['SECRET_KEY'] = config.SECRET_KEY

db.init_app(app)
CORS(app, supports_credentials=True)

# ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# create tables if not exist
with app.app_context():
    db.create_all()

# ---------- helpers ----------
def get_client_ip():
    forwarded = request.headers.get('X-Forwarded-For', None)
    if forwarded:
        return forwarded.split(',')[0].strip()
    return request.remote_addr

def ip_in_campus(ip_str):
    try:
        ipaddr = ipaddress.ip_address(ip_str)
    except Exception:
        return False
    for cidr in config.CAMPUS_CIDRS:
        try:
            net = ipaddress.ip_network(cidr.strip())
            if ipaddr in net:
                return True
        except Exception:
            continue
    return False

def campus_required(fn):
    def wrapper(*a, **k):
        ip = get_client_ip() or ""
        if not ip_in_campus(ip):
            return jsonify({"error":"Access allowed only from campus network", "client_ip": ip}), 403
        return fn(*a, **k)
    wrapper.__name__ = fn.__name__
    return wrapper

def make_tracking_id(category):
    # Create category prefix
    prefix = {
        "Maintenance": "MNT",
        "Security": "SEC",
        "Parking": "PRK",
        "Transportation": "TRN",
        "Canteen": "CNT",
        "Library": "LIB",
        "Department": "DPT",
        "Other": "GEN"
    }.get(category, "GEN")
    
    # Get current time components
    timestamp = datetime.utcnow()
    date_part = timestamp.strftime("%y%m%d")  # YYMMDD
    time_part = timestamp.strftime("%H%M")    # HHMM
    
    # Generate random part
    random_part = uuid.uuid4().hex[:4].upper()
    
    # Combine all parts: KSSEM-{CATEGORY}-{YYMMDD}-{HHMM}-{RANDOM}
    return f"KSSEM-{prefix}-{date_part}-{time_part}-{random_part}"

# ---------- web routes for frontend (templates) ----------
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/department")
def department():
    return render_template("department.html")

@app.route("/maintenance")
def maintenance():
    return render_template("maintenance.html")

@app.route("/canteen")
def canteen():
    return render_template("canteen.html")

@app.route("/security")
def security():
    return render_template("security.html")

@app.route("/parking")
def parking():
    return render_template("parking.html")

@app.route("/transportation")
def transportation():
    return render_template("transportation.html")

@app.route("/library")
def library():
    return render_template("library.html")

@app.route("/others")
def others():
    return render_template("others.html")

@app.route("/complaint")
def complaint_form():
    # expects category & optional sub in query params
    return render_template("complaint.html")

@app.route("/complaints")
def complaints_page():
    return render_template("complaints.html")

@app.route("/admin-login")
def admin_login_page():
    return render_template("admin-login.html")

@app.route("/admin-dashboard")
def admin_dashboard_page():
    return render_template("admin-dashboard.html")

# ---------- API endpoints ----------
@app.route("/api/health")
def health():
    return jsonify({"status":"ok"})

@app.route("/api/complaints", methods=["POST"])
@campus_required
def create_complaint():
    """
    Accept multipart/form-data or JSON:
    fields: title, description, category, subcategory, location, contact
    image: file upload (field 'image') OR image_base64 in form/json
    """
    # parse fields
    title = request.form.get('title') or (request.json.get('title') if request.is_json else None)
    description = request.form.get('description') or (request.json.get('description') if request.is_json else None)
    category = request.form.get('category') or (request.json.get('category') if request.is_json else None)
    subcategory = request.form.get('subcategory') or (request.json.get('subcategory') if request.is_json else None)
    location = request.form.get('location') or (request.json.get('location') if request.is_json else None)
    contact = request.form.get('contact') or (request.json.get('contact') if request.is_json else None)

    if not title or not description or not category:
        return jsonify({"error":"title, description and category required"}), 400

    image_path = None

    # file upload
    if 'image' in request.files and request.files['image'].filename:
        f = request.files['image']
        fn = secure_filename(f.filename)
        unique = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}_{fn}"
        save_path = os.path.join(app.config['UPLOAD_FOLDER'], unique)
        f.save(save_path)
        image_path = unique
    else:
        # base64 field
        data = None
        if request.is_json:
            data = request.json.get('image_base64')
        else:
            data = request.form.get('image_base64')
        if data:
            if "," in data:
                header, b64 = data.split(",",1)
            else:
                b64 = data
                header = ""
            try:
                binary = base64.b64decode(b64)
                ext = ".png"
                if "jpeg" in header or "jpg" in header: ext = ".jpg"
            except Exception:
                return jsonify({"error":"Invalid base64 image"}), 400
            unique = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{uuid.uuid4().hex[:6]}{ext}"
            save_path = os.path.join(app.config['UPLOAD_FOLDER'], unique)
            with open(save_path,"wb") as fh:
                fh.write(binary)
            image_path = unique

    tracking = make_tracking_id(category)
    complaint = Complaint(
        tracking_id=tracking,
        title=title,
        description=description,
        category=category,
        subcategory=subcategory,
        location=location,
        contact=contact,
        image_path=image_path,
        status="Pending",
        created_at=datetime.utcnow()
    )
    db.session.add(complaint)
    db.session.commit()

    return jsonify({
        "id": complaint.id,
        "tracking_id": complaint.tracking_id,
        "status": complaint.status
    }), 201

@app.route("/uploads/<path:filename>")
def uploaded_file(filename):
    return send_from_directory(app.config['UPLOAD_FOLDER'], filename)

@app.route("/api/admin/login", methods=["POST"])
def api_admin_login():
    body = request.json or {}
    selection = body.get("selection")
    pwd = body.get("password")
    if not selection or not pwd:
        return jsonify({"error":"selection & password required"}), 400
    real = config.ADMIN_PASSWORDS.get(selection)
    if real and pwd == real:
        token = uuid.uuid4().hex
        # demo: return token (not used for real auth)
        return jsonify({"token": token, "selection": selection})
    return jsonify({"error":"invalid credentials"}), 401

@app.route("/api/admin/complaints", methods=["GET"])
def api_admin_list():
    sel = request.args.get("selection")
    if not sel:
        return jsonify({"error":"selection required"}), 400
    q = request.args.get("q")
    status = request.args.get("status")
    sort = request.args.get("sort", "created_at")

    query = Complaint.query
    if sel.startswith("Department::"):
        sub = sel.split("::",1)[1]
        query = query.filter(Complaint.category=="Department", Complaint.subcategory==sub)
    else:
        query = query.filter(Complaint.category==sel)

    if status:
        query = query.filter(Complaint.status==status)
    if q:
        like = f"%{q}%"
        query = query.filter((Complaint.title.ilike(like)) | (Complaint.description.ilike(like)) | (Complaint.tracking_id.ilike(like)))

    if sort == "status":
        query = query.order_by(Complaint.status, Complaint.created_at.desc())
    else:
        query = query.order_by(Complaint.created_at.desc())

    results = []
    for c in query.all():
        results.append({
            "id": c.id,
            "tracking_id": c.tracking_id,
            "title": c.title,
            "description": c.description,
            "category": c.category,
            "subcategory": c.subcategory,
            "location": c.location,
            "contact": c.contact,
            "image_url": (f"/uploads/{c.image_path}" if c.image_path else None),
            "status": c.status,
            "created_at": c.created_at.isoformat()
        })
    return jsonify(results)

@app.route("/api/admin/complaints/<int:cid>", methods=["PATCH"])
def api_admin_update(cid):
    body = request.json or {}
    new_status = body.get("status")
    if not new_status:
        return jsonify({"error":"status required"}), 400
    c = Complaint.query.get_or_404(cid)
    c.status = new_status
    db.session.commit()
    return jsonify({"ok": True, "status": c.status})

@app.route("/api/admin/complaints/<int:cid>", methods=["DELETE"])
def api_admin_delete(cid):
    c = Complaint.query.get_or_404(cid)
    if c.image_path:
        p = os.path.join(app.config['UPLOAD_FOLDER'], c.image_path)
        try:
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass
    db.session.delete(c)
    db.session.commit()
    return jsonify({"ok": True})

@app.route("/api/admin/export.csv", methods=["GET"])
def api_export_csv():
    sel = request.args.get("selection")
    if not sel:
        return jsonify({"error":"selection required"}), 400
    query = Complaint.query
    if sel.startswith("Department::"):
        sub = sel.split("::",1)[1]
        query = query.filter(Complaint.category=="Department", Complaint.subcategory==sub)
    else:
        query = query.filter(Complaint.category==sel)
    rows = [{
        "tracking_id": c.tracking_id,
        "title": c.title,
        "description": c.description,
        "category": c.category,
        "subcategory": c.subcategory or "",
        "location": c.location or "",
        "contact": c.contact or "",
        "status": c.status,
        "created_at": c.created_at
    } for c in query.all()]
    df = pd.DataFrame(rows)
    buf = io.StringIO()
    df.to_csv(buf, index=False)
    mem = buf.getvalue()
    return Response(mem, mimetype="text/csv",
                    headers={"Content-disposition": f"attachment; filename=complaints_{sel.replace('::','_')}.csv"})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
