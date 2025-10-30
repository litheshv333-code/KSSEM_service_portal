import os

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Example campus CIDRs - replace with your real campus public IP ranges
CAMPUS_CIDRS = os.getenv("CAMPUS_CIDRS", "203.0.113.0/24,198.51.100.0/24").split(",")

UPLOAD_FOLDER = os.getenv("UPLOAD_FOLDER", os.path.join(BASE_DIR, "uploads"))
os.makedirs(UPLOAD_FOLDER, exist_ok=True)

DATABASE_URI = os.getenv("DATABASE_URI", "sqlite:///" + os.path.join(BASE_DIR, "kssem.db"))
SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")

# Demo admin passwords (frontend and backend check)
ADMIN_PASSWORDS = {
    "Maintenance": "maint123",
    "Security": "sec123",
    "Parking": "park123",
    "Transportation": "trans123",
    "Canteen": "canteen123",
    "Other": "other123",
    "Department::CSE": "cse123",
    "Department::ECE": "ece123",
    "Department::AIDS": "aids123",
    "Department::MECH": "mech123",
    "Department::CIVIL": "civil123",
    "Department::CSBS": "csbs123",
}
