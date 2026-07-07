"""
Flask backend for the Medicine Recommendation System.
Serves the API and frontend static files.
"""

import os
from flask import Flask, request, jsonify, send_from_directory, redirect, session # type: ignore
from werkzeug.security import generate_password_hash, check_password_hash # type: ignore
from flask_cors import CORS # type: ignore
import requests
from googlesearch import search as gsearch
from bs4 import BeautifulSoup
from dotenv import load_dotenv # type: ignore
import json
import glob
import hashlib
import time

load_dotenv(override=True)

from medicine_engine import ( # type: ignore
    recommend_by_symptoms,
    search_by_disease,
    get_medicine_detail,
    get_stats,
    get_available_symptoms,
)
from db import ping, get_users_collection, get_history_collection # type: ignore
from datetime import datetime, timedelta
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask_talisman import Talisman

app = Flask(__name__, static_folder=None)
app.secret_key = os.getenv("FLASK_SECRET_KEY", "super_secret_default_key")
CORS(app)

# Application Level Defenses
app.config['MAX_CONTENT_LENGTH'] = 2 * 1024 * 1024  # 2MB max payload
app.config['SESSION_COOKIE_SECURE'] = os.getenv("FLASK_ENV") == "production"
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'

Talisman(app, 
    content_security_policy={
        'default-src': ["'self'"],
        'script-src': ["'self'", "'unsafe-inline'", "'unsafe-eval'", "https://cdn.jsdelivr.net", "https://unpkg.com", "https://cdnjs.cloudflare.com"],
        'style-src': ["'self'", "'unsafe-inline'", "https://fonts.googleapis.com", "https://unpkg.com"],
        'font-src': ["'self'", "https://fonts.gstatic.com"],
        'img-src': ["'self'", "data:", "https://*.tile.openstreetmap.org", "https://unpkg.com", "https://tile.openstreetmap.org"],
        'worker-src': ["'self'", "blob:"],
        'connect-src': ["'self'", "https://api.geoapify.com"]
    },
    force_https=False
)

limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["100 per minute"],
    storage_uri="memory://"
)

FRONTEND_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend")
LOGIN_DIR = os.path.join(os.path.dirname(__file__), "..", "frontend", "auth")

GOOGLE_CLIENT_ID = None
GOOGLE_CLIENT_SECRET = None
GOOGLE_REDIRECT_URI = "http://localhost:5000/callback"

# Load Google credentials dynamically from the root folder
client_secret_files = glob.glob(os.path.join(os.path.dirname(__file__), "..", "client_secret_*.json"))
if client_secret_files:
    try:
        with open(client_secret_files[0], 'r') as f:
            secret_data = json.load(f)
            web_data = secret_data.get("web", {})
            GOOGLE_CLIENT_ID = web_data.get("client_id")
            GOOGLE_CLIENT_SECRET = web_data.get("client_secret")
            if web_data.get("redirect_uris"):
                GOOGLE_REDIRECT_URI = web_data["redirect_uris"][0]
    except Exception as e:
        print(f"Failed to load Google credentials: {e}")


# ---------------------------------------------------------------------------
# Static file serving and routing
# ---------------------------------------------------------------------------

@app.route("/")
def serve_login():
    if "user_email" in session:
        return redirect("/app/")
    return send_from_directory(LOGIN_DIR, "index.html")

@app.route("/css/style.css")
def serve_login_css():
    return send_from_directory(os.path.join(LOGIN_DIR, "css"), "style.css")

@app.route("/js/script.js")
def serve_login_js():
    return send_from_directory(os.path.join(LOGIN_DIR, "js"), "script.js")

@app.route("/callback")
def callback():
    code = request.args.get("code")
    if not code:
        return jsonify({"error": "No code provided"}), 400

    token_url = "https://oauth2.googleapis.com/token"
    token_data = {
        "code": code,
        "client_id": GOOGLE_CLIENT_ID,
        "client_secret": GOOGLE_CLIENT_SECRET,
        "redirect_uri": GOOGLE_REDIRECT_URI,
        "grant_type": "authorization_code"
    }

    try:
        # Get token
        token_resp = requests.post(token_url, data=token_data)
        token_resp.raise_for_status()
        tokens = token_resp.json()
        access_token = tokens.get("access_token")

        # Get user info
        userinfo_url = "https://www.googleapis.com/oauth2/v2/userinfo"
        userinfo_resp = requests.get(userinfo_url, headers={"Authorization": f"Bearer {access_token}"})
        userinfo_resp.raise_for_status()
        user_info = userinfo_resp.json()

        email = user_info.get("email")
        name = user_info.get("name")
        
        if not email:
            return jsonify({"error": "Could not get email from Google"}), 400

        # Login/Signup logic
        users_coll = get_users_collection()
        user = users_coll.find_one({"email": email})
        
        if not user:
            # Create user
            users_coll.insert_one({
                "name": name,
                "email": email,
                "password": "", # No password for Google users
                "auth_type": "google"
            })

        session["user_email"] = email
        return redirect("/app/")
        
    except requests.exceptions.RequestException as e:
        return jsonify({"error": f"Failed to authenticate with Google: {str(e)}"}), 500

@app.route("/app/")
def serve_app_index():
    if "user_email" not in session:
        return redirect("/")
    return send_from_directory(FRONTEND_DIR, "index.html")

from functools import wraps
from flask import Response

def check_admin_auth(username, password):
    expected_username = os.getenv("ADMIN_USERNAME", "admin")
    expected_password = os.getenv("ADMIN_PASSWORD", "admin123")
    return username == expected_username and password == expected_password

def requires_admin_auth(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        auth = request.authorization
        if not auth or not check_admin_auth(auth.username, auth.password):
            return Response(
                "Could not verify your access level for that URL.\nYou have to login with proper credentials", 
                401,
                {'WWW-Authenticate': 'Basic realm="Admin Access"'}
            )
        return f(*args, **kwargs)
    return decorated

@app.route("/admin")
@requires_admin_auth
def serve_admin():
    """Serve the admin dashboard directly."""
    return send_from_directory(FRONTEND_DIR, "admin.html")

@app.route("/app/<path:filename>")
def serve_app_static(filename):
    if filename.endswith(".html") and "user_email" not in session:
        return redirect("/")
    return send_from_directory(FRONTEND_DIR, filename)


# ---------------------------------------------------------------------------
# API endpoints
# ---------------------------------------------------------------------------

@app.route("/login/google")
def login_google():
    """Redirects to Google's OAuth 2.0 consent screen."""
    if not GOOGLE_CLIENT_ID:
        return jsonify({"error": "Google Auth is not configured"}), 501
    
    auth_url = (
        "https://accounts.google.com/o/oauth2/v2/auth"
        "?response_type=code"
        f"&client_id={GOOGLE_CLIENT_ID}"
        f"&redirect_uri={GOOGLE_REDIRECT_URI}"
        "&scope=openid%20email%20profile"
        "&access_type=offline"
    )
    return redirect(auth_url)

@app.route("/signup", methods=["POST"])
@limiter.limit("5 per hour")
def signup():
    if request.is_json:
        data = request.get_json()
        name = data.get("name")
        email = data.get("email")
        password = data.get("password")
    else:
        name = request.form.get("name")
        email = request.form.get("email")
        password = request.form.get("password")

    if not name or not email or not password:
        return jsonify({"success": False, "message": "Please fill in all fields."}), 400

    users_coll = get_users_collection()
    if users_coll.find_one({"email": email}):
        return jsonify({"success": False, "message": "An account with this email already exists. Please sign in instead."}), 409

    hashed_pw = generate_password_hash(password)
    users_coll.insert_one({"name": name, "email": email, "password": hashed_pw})
    
    session["user_email"] = email
    return jsonify({"success": True, "redirect": "/app/"})


@app.route("/login", methods=["POST"])
@limiter.limit("5 per minute")
def login():
    if request.is_json:
        data = request.get_json()
        email = data.get("email")
        password = data.get("password")
    else:
        email = request.form.get("email")
        password = request.form.get("password")

    if not email or not password:
        return jsonify({"success": False, "message": "Please enter both email and password."}), 400

    users_coll = get_users_collection()
    user = users_coll.find_one({"email": email})
    
    if not user:
        return jsonify({"success": False, "message": "No account found with this email. Please sign up first."}), 401
    
    # Check if account is locked
    now = datetime.utcnow()
    if user.get("locked_until") and user["locked_until"] > now:
        return jsonify({"success": False, "message": "Account locked due to too many failed attempts. Try again in 15 minutes."}), 403
    
    if user.get("auth_type") == "google":
        return jsonify({"success": False, "message": "This account is linked with Google. Please use the 'Sign in with Google' button."}), 401

    if not check_password_hash(user["password"], password):
        failed_attempts = user.get("failed_login_attempts", 0) + 1
        updates = {"failed_login_attempts": failed_attempts}
        if failed_attempts >= 5:
            updates["locked_until"] = now + timedelta(minutes=15)
        users_coll.update_one({"email": email}, {"$set": updates})
        return jsonify({"success": False, "message": "Incorrect password. Please try again."}), 401
    
    # Reset failed attempts on success
    if user.get("failed_login_attempts", 0) > 0 or user.get("locked_until"):
        users_coll.update_one({"email": email}, {"$unset": {"failed_login_attempts": "", "locked_until": ""}})

    session["user_email"] = email
    return jsonify({"success": True, "redirect": "/app/"})

@app.route("/logout")
def logout():
    session.pop("user_email", None)
    return redirect("/")

@app.route("/api/symptoms", methods=["GET"])
def api_symptoms():
    """Return available symptom categories."""
    return jsonify({
        "symptoms": get_available_symptoms(),
        "total": len(get_available_symptoms()),
    })


@app.route("/api/stats", methods=["GET"])
def api_stats():
    """Return database statistics."""
    try:
        stats = get_stats()
        return jsonify(stats)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/recommend", methods=["POST"])
def api_recommend():
    """
    Recommend medicines based on symptoms + patient profile.
    
    Body JSON:
    {
        "symptoms": ["Fever", "Headache"],
        "age_group": "adult",          // optional: child, adult, elderly, general
        "conditions": ["Diabetes"],    // optional: existing conditions
        "page": 1,                     // optional
        "per_page": 20                 // optional
    }
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "Request body required"}), 400

    symptoms = data.get("symptoms", [])
    age_group = data.get("age_group", "general")
    conditions = data.get("conditions", [])
    weight = data.get("weight", "")
    gender = data.get("gender", "")
    page = data.get("page", 1)
    per_page = data.get("per_page", 20)

    if not symptoms:
        return jsonify({"error": "At least one symptom is required"}), 400

    try:
        user_email = session.get("user_email", "anonymous")
        history_coll = get_history_collection()
        history_coll.insert_one({
            "user_email": user_email,
            "type": "symptom_recommendation",
            "symptoms": symptoms,
            "age_group": age_group,
            "conditions": conditions,
            "weight": weight,
            "gender": gender,
            "timestamp": datetime.utcnow()
        })
    except Exception as e:
        print("Failed to save history:", e)

    try:
        results = recommend_by_symptoms(
            symptoms=symptoms,
            age_group=age_group,
            conditions=conditions,
            weight=weight,
            gender=gender,
            page=page,
            per_page=per_page,
        )

        # Prepend Google-recommended popular medicines (page 1 only)
        if page == 1:
            try:
                predicted = results.get("predicted_diseases", [])
                popular = get_popular_medicines(symptoms, predicted)
                if popular:
                    # Remove duplicates from DB results
                    popular_names = {m.get("name", "").lower() for m in popular}
                    db_results = [
                        r for r in results.get("results", [])
                        if r.get("name", "").lower() not in popular_names
                    ]
                    results["results"] = popular + db_results
            except Exception as e:
                print(f"[Popular Meds] Error prepending popular medicines: {e}")

        return jsonify(results)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/search", methods=["POST"])
def api_search():
    """
    Search medicines by disease keyword.
    
    Body JSON:
    {
        "keyword": "diabetes",
        "age_group": "adult",    // optional
        "page": 1,              // optional
        "per_page": 20          // optional
    }
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "Request body required"}), 400

    keyword = data.get("keyword", "")
    age_group = data.get("age_group", "general")
    weight = data.get("weight", "")
    gender = data.get("gender", "")
    page = data.get("page", 1)
    per_page = data.get("per_page", 20)

    if not keyword:
        return jsonify({"error": "Search keyword is required"}), 400

    try:
        user_email = session.get("user_email", "anonymous")
        history_coll = get_history_collection()
        history_coll.insert_one({
            "user_email": user_email,
            "type": "disease_search",
            "keyword": keyword,
            "age_group": age_group,
            "weight": weight,
            "gender": gender,
            "timestamp": datetime.utcnow()
        })
    except Exception as e:
        print("Failed to save history:", e)

    try:
        results = search_by_disease(
            keyword=keyword,
            age_group=age_group,
            weight=weight,
            gender=gender,
            page=page,
            per_page=per_page,
        )

        # If no results on page 1, auto-enrich from Google and retry
        if page == 1 and results.get("total", 0) == 0:
            try:
                enrich_db_for_disease(keyword)
                # Re-run search after enrichment
                results = search_by_disease(
                    keyword=keyword,
                    age_group=age_group,
                    weight=weight,
                    gender=gender,
                    page=page,
                    per_page=per_page,
                )
            except Exception as e:
                print(f"[Disease Enrich] Error: {e}")

        return jsonify(results)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


GEOAPIFY_API_KEY = os.getenv("GEOAPIFY_API_KEY", "")

@app.route("/api/places", methods=["GET"])
def api_places():
    """Proxy requests to Geoapify Places API."""
    if not GEOAPIFY_API_KEY:
        return jsonify({"error": "Geoapify API key not configured."}), 501

    categories = request.args.get("categories", "")
    filter_val = request.args.get("filter", "")
    limit = request.args.get("limit", "50")

    if not categories or not filter_val:
        return jsonify({"error": "Missing categories or filter parameters."}), 400

    url = f"https://api.geoapify.com/v2/places?categories={categories}&filter={filter_val}&limit={limit}&apiKey={GEOAPIFY_API_KEY}"

    try:
        resp = requests.get(url)
        resp.raise_for_status()
        return jsonify(resp.json())
    except requests.exceptions.RequestException as e:
         return jsonify({"error": f"Failed to fetch places from Geoapify: {str(e)}"}), 500


@app.route("/api/medicine/<medicine_id>", methods=["GET"])
def api_medicine_detail(medicine_id):
    """Get full details for a specific medicine."""
    try:
        med = get_medicine_detail(medicine_id)
        if not med:
            return jsonify({"error": "Medicine not found"}), 404
        return jsonify(med)
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/history", methods=["GET"])
def api_history():
    """Get the search history for the logged-in user."""
    user_email = session.get("user_email")
    if not user_email:
        return jsonify({"error": "Unauthorized"}), 401
    
    try:
        history_coll = get_history_collection()
        cursor = history_coll.find({"user_email": user_email}).sort("timestamp", -1).limit(50)
        history = []
        for doc in cursor:
            doc["_id"] = str(doc["_id"])
            if "timestamp" in doc and hasattr(doc["timestamp"], "isoformat"):
                doc["timestamp"] = doc["timestamp"].isoformat() + "Z"
            history.append(doc)
        return jsonify({"history": history})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/stats", methods=["GET"])
def api_admin_stats():
    """Get aggregated analytics for the admin dashboard."""
    # if not session.get("user_email"):
    #     return jsonify({"error": "Unauthorized"}), 401
    
    try:
        users_coll = get_users_collection()
        history_coll = get_history_collection()
        
        total_users = users_coll.count_documents({})
        total_searches = history_coll.count_documents({})
        
        pipeline_symptoms = [
            {"$match": {"type": "symptom_recommendation"}},
            {"$unwind": "$symptoms"},
            {"$group": {"_id": "$symptoms", "count": {"$sum": 1}}},
            {"$sort": {"count": -1}},
            {"$limit": 5}
        ]
        top_symptoms = list(history_coll.aggregate(pipeline_symptoms))
        
        pipeline_age = [
            {"$group": {"_id": "$age_group", "count": {"$sum": 1}}}
        ]
        age_groups = list(history_coll.aggregate(pipeline_age))
        
        return jsonify({
            "total_users": total_users,
            "total_searches": total_searches,
            "top_symptoms": [{"symptom": t["_id"], "count": t["count"]} for t in top_symptoms],
            "age_groups": {t["_id"]: t["count"] for t in age_groups if t["_id"]}
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/medicines", methods=["GET"])
def api_admin_medicines():
    """List all medicines with pagination and optional search."""
    # if not session.get("user_email"):
    #     return jsonify({"error": "Unauthorized"}), 401

    try:
        from db import get_medicines_collection
        meds_coll = get_medicines_collection()

        q = request.args.get("q", "").strip()
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))
        per_page = min(per_page, 100)  # Cap at 100

        query = {}
        if q:
            query = {
                "$or": [
                    {"name": {"$regex": q, "$options": "i"}},
                    {"brand_name": {"$regex": q, "$options": "i"}},
                    {"medicine_type": {"$regex": q, "$options": "i"}},
                    {"indication": {"$regex": q, "$options": "i"}},
                    {"disease_keywords": {"$regex": q, "$options": "i"}},
                ]
            }

        total = meds_coll.count_documents(query)
        skip = (page - 1) * per_page
        medicines = list(
            meds_coll.find(query)
            .sort("name", 1)
            .skip(skip)
            .limit(per_page)
        )

        # Convert ObjectId to string
        for med in medicines:
            med["_id"] = str(med["_id"])

        return jsonify({
            "medicines": medicines,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": (total + per_page - 1) // per_page
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# Admin CRUD — Users
# ---------------------------------------------------------------------------

@app.route("/api/admin/users", methods=["GET"])
@requires_admin_auth
def api_admin_users():
    """List all registered users."""
    try:
        users_coll = get_users_collection()
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))
        per_page = min(per_page, 100)
        q = request.args.get("q", "").strip()

        query = {}
        if q:
            query = {
                "$or": [
                    {"name": {"$regex": q, "$options": "i"}},
                    {"email": {"$regex": q, "$options": "i"}},
                ]
            }

        total = users_coll.count_documents(query)
        skip = (page - 1) * per_page
        users = list(
            users_coll.find(query)
            .sort("_id", -1)
            .skip(skip)
            .limit(per_page)
        )

        for u in users:
            u["_id"] = str(u["_id"])
            if "password" in u:
                del u["password"]

        return jsonify({
            "users": users,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": (total + per_page - 1) // per_page
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/users/<user_id>", methods=["DELETE"])
@requires_admin_auth
def api_admin_delete_user(user_id):
    """Delete a user by ID."""
    try:
        from bson import ObjectId
        users_coll = get_users_collection()
        result = users_coll.delete_one({"_id": ObjectId(user_id)})
        if result.deleted_count == 0:
            return jsonify({"error": "User not found"}), 404
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# Admin CRUD — History Records
# ---------------------------------------------------------------------------

@app.route("/api/admin/history", methods=["GET"])
@requires_admin_auth
def api_admin_history():
    """List all search history records."""
    try:
        history_coll = get_history_collection()
        page = int(request.args.get("page", 1))
        per_page = int(request.args.get("per_page", 20))
        per_page = min(per_page, 100)
        q = request.args.get("q", "").strip()

        query = {}
        if q:
            query = {
                "$or": [
                    {"user_email": {"$regex": q, "$options": "i"}},
                    {"type": {"$regex": q, "$options": "i"}},
                ]
            }

        total = history_coll.count_documents(query)
        skip = (page - 1) * per_page
        records = list(
            history_coll.find(query)
            .sort("timestamp", -1)
            .skip(skip)
            .limit(per_page)
        )

        for r in records:
            r["_id"] = str(r["_id"])

        return jsonify({
            "records": records,
            "total": total,
            "page": page,
            "per_page": per_page,
            "total_pages": (total + per_page - 1) // per_page
        })
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# ---------------------------------------------------------------------------
# Admin CRUD — Medicines (Add / Edit / Delete)
# ---------------------------------------------------------------------------

@app.route("/api/admin/medicines", methods=["POST"])
@requires_admin_auth
def api_admin_add_medicine():
    """Add a new medicine to the database."""
    try:
        from db import get_medicines_collection
        meds_coll = get_medicines_collection()
        data = request.get_json()
        if not data or not data.get("name"):
            return jsonify({"error": "Medicine name is required"}), 400

        result = meds_coll.insert_one(data)
        return jsonify({"success": True, "id": str(result.inserted_id)}), 201
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/medicines/<med_id>", methods=["PUT"])
@requires_admin_auth
def api_admin_update_medicine(med_id):
    """Update an existing medicine."""
    try:
        from bson import ObjectId
        from db import get_medicines_collection
        meds_coll = get_medicines_collection()
        data = request.get_json()
        if not data:
            return jsonify({"error": "No data provided"}), 400

        # Don't let them overwrite _id
        data.pop("_id", None)

        result = meds_coll.update_one({"_id": ObjectId(med_id)}, {"$set": data})
        if result.matched_count == 0:
            return jsonify({"error": "Medicine not found"}), 404
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/admin/medicines/<med_id>", methods=["DELETE"])
@requires_admin_auth
def api_admin_delete_medicine(med_id):
    """Delete a medicine from the database."""
    try:
        from bson import ObjectId
        from db import get_medicines_collection
        meds_coll = get_medicines_collection()
        result = meds_coll.delete_one({"_id": ObjectId(med_id)})
        if result.deleted_count == 0:
            return jsonify({"error": "Medicine not found"}), 404
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


GROQ_API_KEY = os.getenv("GROQ_API_KEY", "")
GROQ_API_URL = os.getenv("GROQ_API_URL", "https://api.groq.com/openai/v1/chat/completions")


def enrich_medicine_from_web(medicine_name):
    """
    Search Google for the medicine, scrape text, and use Groq to structure it.
    """
    query = f"{medicine_name} medicine uses side effects interactions warnings"
    context_text = ""
    
    try:
        # Search Google - get top 3 relevant links
        links = []
        for url in gsearch(query, num_results=3):
            links.append(url)
            if len(links) >= 3:
                break
        
        # Scrape content from links
        for url in links:
            try:
                resp = requests.get(url, timeout=5, headers={"User-Agent": "Mozilla/5.0"})
                if resp.status_code == 200:
                    soup = BeautifulSoup(resp.text, 'lxml')
                    # Remove script and style elements
                    for script in soup(["script", "style"]):
                        script.decompose()
                    text = soup.get_text(separator=' ')
                    # Clean up whitespace and limit length
                    lines = (line.strip() for line in text.splitlines())
                    chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
                    text = ' '.join(chunk for chunk in chunks if chunk)
                    context_text += f"\n--- Source: {url} ---\n{text[:2000]}\n"
            except Exception as e:
                print(f"Failed to scrape {url}: {e}")
                
    except Exception as e:
        print(f"Google search failed: {e}")

    # Comprehensive Groq Prompt
    prompt = f"""You are a medical data extraction expert.
Scrape the provided web context for the medicine '{medicine_name}'.
Extracted Context:
{context_text[:6000]}

Please provide accurate pharmacological data for '{medicine_name}' matching our database schema.
If the context is empty, use your internal medical knowledge, but prioritize web context.

Return ONLY valid JSON without any markdown formatting wrappers.
Ensure all list fields are actual JSON arrays.

JSON Schema:
{{
  "name": "{medicine_name.title()}",
  "brand_name": "Common brand names",
  "medicine_type": "tablet/syrup/injection/etc",
  "age_group": "pediatric/adult/elderly/general",
  "weight_range": "e.g. >50kg or N/A",
  "gender_notes": "e.g. avoid in pregnancy or no specific notes",
  "indication": "Short single-sentence primary use",
  "disease_treated_raw": "Detailed list of diseases treated",
  "disease_keywords": ["keyword1", "keyword2"],
  "dosage_raw": "Typical dosage instructions",
  "dosage_short": "Brief dosage summary",
  "side_effects_raw": "Detailed common and serious side effects",
  "common_symptoms": ["symptom1", "symptom2"],
  "conditions_warnings": ["Warning 1", "Warning 2"],
  "drug_interactions": ["Interactions with X", "Interactions with Y"]
}}"""

    headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": prompt}],
        "response_format": {"type": "json_object"}
    }
    
    try:
        resp = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=30)
        resp_json = resp.json()
        if "choices" in resp_json and len(resp_json["choices"]) > 0:
            text = resp_json["choices"][0]["message"]["content"]
            import json
            return json.loads(text)
    except Exception as e:
        print(f"Groq enrichment failed: {e}")
        
    return None


# ---------------------------------------------------------------------------
# Google-Recommended Popular Medicines (with 24h in-memory cache)
# ---------------------------------------------------------------------------

_popular_meds_cache = {}
_POPULAR_CACHE_TTL = 86400  # 24 hours


def get_popular_medicines(symptoms, predicted_diseases=None):
    """
    Use Groq AI to identify the top 2 well-known medicines for given symptoms.
    Results are cached per unique symptom set for 24 hours.
    """
    if not GROQ_API_KEY or not symptoms:
        return []

    # Cache key from sorted, lowercased symptoms
    cache_key = hashlib.md5(
        ",".join(sorted(s.lower().strip() for s in symptoms)).encode()
    ).hexdigest()

    cached = _popular_meds_cache.get(cache_key)
    if cached and (time.time() - cached["ts"]) < _POPULAR_CACHE_TTL:
        return [{**m} for m in cached["meds"]]  # shallow copies

    # --- Ask Groq for 2 well-known medicine names ---
    symptoms_str = ", ".join(symptoms)
    disease_hint = ""
    if predicted_diseases:
        disease_hint = f"\nThe predicted condition is: {', '.join(predicted_diseases)}."

    prompt = (
        f"You are a medical expert. A patient reports these symptoms: {symptoms_str}.{disease_hint}\n"
        "What are the 2 most well-known, widely used medicines "
        "(prefer common OTC or first-line prescription) for these symptoms?\n"
        "Return ONLY a valid JSON array of exactly 2 generic medicine names.\n"
        'Example: ["Paracetamol", "Ibuprofen"]\n'
        "No explanation, no markdown — just the JSON array."
    )

    headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
    }

    try:
        resp = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=15)
        resp_json = resp.json()
        if "choices" not in resp_json or not resp_json["choices"]:
            return []
        raw = resp_json["choices"][0]["message"]["content"].strip()
        medicine_names = json.loads(raw)
        if not isinstance(medicine_names, list):
            return []
        medicine_names = [
            n.strip() for n in medicine_names
            if isinstance(n, str) and n.strip()
        ][:2]
    except Exception as e:
        print(f"[Popular Meds] Groq lookup failed: {e}")
        return []

    if not medicine_names:
        return []

    # --- Resolve each name against DB (or enrich from web) ---
    from db import get_medicines_collection
    meds_coll = get_medicines_collection()
    popular = []

    for med_name in medicine_names:
        # Case-insensitive exact match first
        doc = meds_coll.find_one(
            {"name": {"$regex": f"^{med_name}$", "$options": "i"}}
        )
        if not doc:
            # Broader partial match
            doc = meds_coll.find_one(
                {"name": {"$regex": med_name, "$options": "i"}}
            )

        if doc:
            doc.pop("_id", None)
        else:
            # Not in DB — scrape Google, structure via AI, and insert
            try:
                doc = enrich_medicine_from_web(med_name)
                if doc:
                    doc["source"] = "google-popular"
                    doc["added_at"] = datetime.utcnow()
                    meds_coll.insert_one(doc)
                    doc.pop("_id", None)  # remove ObjectId added by insert
            except Exception as e:
                print(f"[Popular Meds] Enrichment failed for '{med_name}': {e}")
                doc = None

        if doc:
            doc["google_recommended"] = True
            doc["match_score"] = 99.0
            doc["matched_symptoms"] = list(symptoms)
            doc["warnings"] = doc.get("warnings", [])
            popular.append(doc)

    # Cache the result
    _popular_meds_cache[cache_key] = {
        "ts": time.time(),
        "meds": [{**m} for m in popular],
    }

    return popular


# ---------------------------------------------------------------------------
# Auto-enrich DB when disease search finds no medicines
# ---------------------------------------------------------------------------

_enriched_diseases = set()  # track keywords already enriched this session


def enrich_db_for_disease(keyword):
    """
    When no medicines exist for a disease keyword, use Groq AI to identify
    relevant medicines, scrape them from Google, and insert into the DB
    so future searches will find them.
    """
    if not GROQ_API_KEY:
        return

    keyword_lower = keyword.lower().strip()
    if keyword_lower in _enriched_diseases:
        return  # already tried enriching for this keyword

    _enriched_diseases.add(keyword_lower)
    print(f"[Disease Enrich] No results for '{keyword}' — enriching from Google...")

    # --- Ask Groq for medicine names ---
    prompt = (
        f"What are the top 5 most commonly prescribed or well-known medicines "
        f"for treating {keyword}?\n"
        "Return ONLY a valid JSON array of exactly 5 generic medicine names.\n"
        'Example: ["Medicine1", "Medicine2", "Medicine3", "Medicine4", "Medicine5"]\n'
        "No explanation, no markdown — just the JSON array."
    )

    headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
    payload = {
        "model": "llama-3.3-70b-versatile",
        "messages": [{"role": "user", "content": prompt}],
        "temperature": 0.3,
    }

    try:
        resp = requests.post(GROQ_API_URL, headers=headers, json=payload, timeout=15)
        resp_json = resp.json()
        if "choices" not in resp_json or not resp_json["choices"]:
            return
        raw = resp_json["choices"][0]["message"]["content"].strip()
        medicine_names = json.loads(raw)
        if not isinstance(medicine_names, list):
            return
        medicine_names = [
            n.strip() for n in medicine_names
            if isinstance(n, str) and n.strip()
        ][:5]
    except Exception as e:
        print(f"[Disease Enrich] Groq lookup failed: {e}")
        return

    if not medicine_names:
        return

    # --- Resolve each medicine ---
    from db import get_medicines_collection
    meds_coll = get_medicines_collection()

    for med_name in medicine_names:
        # Check if already in DB
        doc = meds_coll.find_one(
            {"name": {"$regex": f"^{med_name}$", "$options": "i"}}
        )

        if doc:
            # Ensure the disease keyword is tagged on this medicine
            existing_kw = [k.lower() for k in doc.get("disease_keywords", [])]
            if keyword_lower not in existing_kw:
                meds_coll.update_one(
                    {"_id": doc["_id"]},
                    {"$addToSet": {"disease_keywords": keyword_lower}},
                )
                print(f"[Disease Enrich] Tagged '{med_name}' with keyword '{keyword}'")
        else:
            # Not in DB — scrape Google, structure via AI, insert
            try:
                enriched = enrich_medicine_from_web(med_name)
                if enriched:
                    # Ensure disease keyword is in disease_keywords
                    if "disease_keywords" not in enriched:
                        enriched["disease_keywords"] = []
                    kw_lower = [k.lower() for k in enriched["disease_keywords"]]
                    if keyword_lower not in kw_lower:
                        enriched["disease_keywords"].append(keyword_lower)
                    enriched["source"] = "google-disease-enrichment"
                    enriched["added_at"] = datetime.utcnow()
                    meds_coll.insert_one(enriched)
                    print(f"[Disease Enrich] Added '{med_name}' for disease '{keyword}'")
            except Exception as e:
                print(f"[Disease Enrich] Failed for '{med_name}': {e}")

    print(f"[Disease Enrich] Enrichment complete for '{keyword}'")

@app.route("/api/medicine_lookup", methods=["POST"])
def api_medicine_lookup():
    """
    Search for a medicine by exact name or text search.
    If not found, use Gemini to gather the info, insert to DB, and return.
    """
    data = request.get_json()
    if not data:
        return jsonify({"error": "Request body required"}), 400
        
    keyword = data.get("keyword", "").strip()
    if len(keyword) < 2:
        return jsonify({"error": "Search keyword must be at least 2 characters."}), 400

    try:
        from db import get_medicines_collection
        meds_coll = get_medicines_collection()
        
        # 1. Search locally
        local_med = meds_coll.find_one({"name": {"$regex": f"^{keyword}$", "$options": "i"}})
        if not local_med:
            # Fallback to broader regex search since text index might not exist
            cursor = meds_coll.find({"name": {"$regex": keyword, "$options": "i"}}).limit(1)
            results = list(cursor)
            if results:
                local_med = results[0]
                
        if local_med:
            local_med["_id"] = str(local_med["_id"])
            return jsonify({"results": [local_med], "source": "database"})
            
        # 2. Not found, use Enrichment Pipeline
        if not GROQ_API_KEY:
             return jsonify({"error": "Medicine not found and Groq API key not configured."}), 404
             
        med_data = enrich_medicine_from_web(keyword)
        
        if not med_data:
            return jsonify({"error": "Failed to gather information for this medicine."}), 500
            
        # Mark as auto-gathered with Google
        med_data["source"] = "auto-gathered-google"
        med_data["search_keyword_used"] = keyword
        med_data["added_at"] = datetime.utcnow()
        
        # 3. Insert and return
        result = meds_coll.insert_one(med_data)
        med_data["_id"] = str(result.inserted_id)
        
        return jsonify({"results": [med_data], "source": "external_enrichment"})
        
    except Exception as e:
        return jsonify({"error": f"Failed to fetch external information: {str(e)}"}), 500

@app.route("/api/compare_analysis", methods=["POST"])
def api_compare_analysis():
    """Generate an AI comparison of selected medicines based strictly on differences."""
    data = request.get_json()
    medicines = data.get("medicines", [])
    
    if len(medicines) < 2:
        return jsonify({"error": "At least 2 medicines are required for comparison."}), 400
        
    if not GROQ_API_KEY:
        return jsonify({"error": "Groq API key not configured for analysis."}), 501
        
    try:
        med_names = [m.get("name", "Unknown") for m in medicines]
        import json
        med_json_str = json.dumps(medicines, indent=2)
        
        prompt = f"""You are an expert pharmacist and medical AI. 
Compare the following medicines side-by-side: {', '.join(med_names)}.
Strictly focus on the core DIFFERENCES in:
1. Dosage
2. Side Effects
3. Uses / Indications
4. Warnings / Precautions

Keep the comparison concise, clinical, and directly highlight the trade-offs or key differences between them. Do not just summarize each independently. Use bullet points and bold text for readability.

Medicine Data:
{med_json_str}
"""
        headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
        payload = {"model": "llama-3.3-70b-versatile", "messages": [{"role": "user", "content": prompt}]}
        resp = requests.post(GROQ_API_URL, headers=headers, json=payload)
        resp_json = resp.json()
        
        reply = ""
        if "choices" in resp_json and len(resp_json["choices"]) > 0:
            reply = resp_json["choices"][0]["message"]["content"]
            
        return jsonify({"analysis": reply})
    except Exception as e:
        return jsonify({"error": f"Failed to generate analysis: {str(e)}"}), 500

@app.route("/api/interactions", methods=["POST"])
def api_interactions():
    """Check drug-drug interactions using Groq AI."""
    data = request.get_json()
    medicines = data.get("medicines", [])

    if len(medicines) < 2:
        return jsonify({"error": "At least 2 medicines are required."}), 400

    if not GROQ_API_KEY:
        return jsonify({"error": "Groq API key not configured."}), 501

    try:
        med_list = ", ".join(medicines)
        prompt = f"""You are an expert clinical pharmacist AI specializing in drug safety.

A user wants to check for interactions between these medicines: {med_list}

Please provide:
1. **Risk Level**: A number from 1 (completely safe to combine) to 10 (extremely dangerous, life-threatening interaction). State this as "RISK_LEVEL: X" on its own line at the very start.
2. **Interaction Summary**: A brief overall summary of whether these drugs can be safely taken together.
3. **Specific Interactions**: For each interacting pair, describe:
   - What the interaction is
   - The mechanism (pharmacokinetic or pharmacodynamic)
   - Potential adverse effects
   - Clinical significance
4. **Recommendations**: What the patient should do (e.g., avoid combination, adjust timing, monitor specific symptoms)

Use clear markdown formatting with bold headers and bullet points. Be clinically accurate but patient-friendly in your language."""

        headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
        payload = {"model": "llama-3.3-70b-versatile", "messages": [{"role": "user", "content": prompt}]}
        resp = requests.post(GROQ_API_URL, headers=headers, json=payload)
        resp_json = resp.json()

        reply = ""
        if "choices" in resp_json and len(resp_json["choices"]) > 0:
            reply = resp_json["choices"][0]["message"]["content"]

        # Parse risk level from the reply
        risk_level = 1
        for line in reply.split("\n"):
            if "RISK_LEVEL:" in line.upper():
                try:
                    num_str = line.split(":")[-1].strip().split("/")[0].strip().split(" ")[0]
                    risk_level = int(float(num_str))
                    risk_level = max(1, min(10, risk_level))
                except (ValueError, IndexError):
                    risk_level = 5

        return jsonify({"risk_level": risk_level, "analysis": reply})
    except Exception as e:
        return jsonify({"error": f"Failed to analyze interactions: {str(e)}"}), 500

@app.route("/api/chat", methods=["POST"])
def api_chat():
    """AI Chatbot endpoint using Gemini API."""
    data = request.get_json()
    if not data:
        return jsonify({"error": "Request body required"}), 400
        
    message = data.get("message", "")
    history = data.get("history", [])
    
    if not message:
        return jsonify({"error": "Message required"}), 400
        
    if not GROQ_API_KEY:
        return jsonify({"response": "I'm a mock assistant! I can see your message but I need GROQ_API_KEY to generate a real response."})
        
    try:
        system_prompt = """You are 'MedRec AI', a friendly and highly capable medical diagnostic assistant.
If the user is simply greeting you (e.g., "hi", "hello"), respond naturally with a polite and helpful conversational greeting. You do not need to follow the strict format below for simple greetings.

HOWEVER, If the user mentions any symptoms or explicitly asks for medicine or medical advice, you MUST IMMEDIATELY recommend specific medicines based on their input. 
CRITICAL: When giving medical advice or medicine recommendations, you MUST use the EXACT format and structure below for your response. Do not include introductory conversational filler.

These medications are typically used to [describe goal, e.g., reduce fever and manage aches]:
 * [Medicine 1 Name]: [Brief description of what it does and when to use it.]
 * [Medicine 2 Name]: [Brief description of what it does and when to use it, including alternatives if not in standard datasets.]

Critical Safety Rules
Before you head to the medicine cabinet, keep these "Golden Rules" in mind:
 * [Rule 1]: [Explanation]
 * [Rule 2]: [Explanation]
 * [Rule 3]: [Explanation]

(If they state something medically incorrect, gently incorporate clarifying context into the goal description, but strictly maintain the formatting). Never refuse to answer by citing that you are an AI or cannot give medical advice."""

        prompt = system_prompt + "\n\nConversation Context:\n"
        for h in history:
            role = "User" if h.get("role") == "user" else "Assistant"
            prompt += f"{role}: {h.get('content')}\n"
            
        # The history already contains the latest user message, so we just ask the assistant to reply.
        prompt += f"Assistant:"
        
        headers = {"Authorization": f"Bearer {GROQ_API_KEY}", "Content-Type": "application/json"}
        payload = {"model": "llama-3.3-70b-versatile", "messages": [{"role": "user", "content": prompt}]}
        resp = requests.post(GROQ_API_URL, headers=headers, json=payload)
        resp_json = resp.json()
        
        reply = ""
        if "choices" in resp_json and len(resp_json["choices"]) > 0:
            reply = resp_json["choices"][0]["message"]["content"]
            
        return jsonify({"response": reply})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


@app.route("/api/health", methods=["GET"])
def api_health():
    """Health check — tests MongoDB connection."""
    db_ok = ping()
    return jsonify({
        "status": "healthy" if db_ok else "unhealthy",
        "database": "connected" if db_ok else "disconnected",
    }), 200 if db_ok else 503


# ---------------------------------------------------------------------------
# Run
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    from waitress import serve
    print("=" * 60)
    print("  Medicine Recommendation System")
    print("  Starting Production WSGI Server (Waitress)...")
    print("=" * 60)

    if ping():
        print("  ✓ MongoDB Atlas connected")
    else:
        print("  ✗ MongoDB Atlas NOT connected — check .env MONGO_URI")

    print(f"  → Serving frontend from: {os.path.abspath(FRONTEND_DIR)}")
    print(f"  → Open http://localhost:5000")
    print("=" * 60)

    serve(app, host="0.0.0.0", port=5000)
