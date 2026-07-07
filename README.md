# MedRec AI — Medicine Recommendation System

MedRec AI is an intelligent medical recommendation platform that maps patient symptoms and disease keywords to highly accurate, well-known, and clinically appropriate medicine recommendations. It leverages machine learning (Random Forest), an extensive custom medical database (MongoDB), and Large Language Models (Groq AI) for real-time auto-enrichment of medical data.

---

## 📁 Repository Structure (What goes on GitHub)

When pushing this project to GitHub, the following structure will be committed:

### Included in GitHub (Committed)
- **`backend/`**
  - `app.py` — The core Flask backend, routing, AI enrichment logic, and Waitress WSGI server.
  - `db.py` — MongoDB connection utility.
  - `medicine_engine.py` — Recommendation algorithm and fuzzy matching logic.
  - `data_loader.py` — Utility for loading data into the ML model.
  - `train_disease_model.py` — Script to train the Random Forest disease predictor.
  - `disease_model.pkl` — The pre-trained ML model artifact (~21MB).
  - `requirements.txt` — Python dependencies for the production environment.
- **`frontend/`**
  - `index.html`, `checker.html`, `compare.html`, etc. — HTML views.
  - `js/` — Frontend logic (e.g., `app.js` for rendering, `api.js` for backend communication).
  - `css/` — Styling and UI components (`style.css`).
  - `auth/` — Authentication related files.
- **`scripts/`**
  - Various python utilities (`clean_dataset.py`, `enrich_dataset_llm.py`, `sync_to_mongodb.py`) used to build and maintain the database.
- **`data/`**
  - `pristine_medicines_database.csv` — The base CSV dataset (Seed data).
- **`main.py`** — Root entry point that shifts context to the `backend/` directory and starts the server.
- **`.gitignore`** — Instructs Git to ignore sensitive and temporary files.
- **`README.md`** — This documentation file.

### Excluded from GitHub (Ignored via `.gitignore`)
> **WARNING:** Never commit these files as they contain sensitive API keys and local environment data.
- `.env` / `backend/.env` — Contains MongoDB credentials, Groq API keys, and secret keys.
- `client_secret_*.json` — Google OAuth credential files.
- `backend/__pycache__/` — Compiled Python bytecodes.
- `node_modules/` or `venv/` — Package dependency folders.

---

## 🚀 Setup & Installation

Follow these instructions to run the project locally.

### 1. Prerequisites
- **Python 3.10+**
- **MongoDB Atlas Account** (or a local MongoDB instance)
- **Groq API Key** (for LLM medical auto-enrichment)
- **Geoapify API Key** (for clinic/hospital locator)

### 2. Install Dependencies
Clone the repository, then install the required Python packages:

```bash
# It is recommended to use a virtual environment
python -m venv venv
source venv/bin/activate  # On Windows use: venv\Scripts\activate

# Install dependencies
pip install -r backend/requirements.txt
```

### 3. Connect MongoDB & Environment Variables
To connect your MongoDB cluster to the project:
1. Go to [MongoDB Atlas](https://www.mongodb.com/cloud/atlas) and create a free cluster.
2. In your cluster, go to **Database Access** and create a user (username and password).
3. Go to **Network Access** and click "Add IP Address", then choose "Allow Access from Anywhere" (`0.0.0.0/0`).
4. Click **Connect** on your cluster, choose **Drivers**, and copy your connection string.
5. Create a `.env` file at the root of the project and paste your connection string (replace `<password>` with your database user password). Ensure the database name is `medicine_db`.

```env
MONGO_URI=mongodb+srv://<username>:<password>@cluster.mongodb.net/medicine_db?retryWrites=true&w=majority
GROQ_API_KEY=gsk_your_groq_api_key_here
GEOAPIFY_API_KEY=your_geoapify_key_here
FLASK_SECRET_KEY=super_secret_random_string_for_sessions
```

### 4. Put the Dataset in the MongoDB Cluster
Before running the application, you need to populate your newly connected MongoDB cluster with the base dataset. We have provided a script that reads the CSV and uploads it automatically.

Run the sync script from the root directory:
```bash
# This reads data/pristine_medicines_database.csv and bulk-inserts it into your cluster
python scripts/sync_to_mongodb.py
```
*(This will safely upsert thousands of medicine records into your database. It might take a minute depending on your network connection).*

### 5. Run the Application
Start the Waitress WSGI server by running the root `main.py` file. (On Windows, ensure UTF-8 encoding is enabled to avoid character map errors).

```bash
# Windows PowerShell
$env:PYTHONIOENCODING="utf-8"
python main.py

# Linux/Mac
PYTHONIOENCODING="utf-8" python main.py
```

The application will start serving on **`http://localhost:5000`**.

---

## ✨ Key Features

1. **AI-Powered Symptom Checker (`/api/recommend`)**
   - Predicts diseases based on input symptoms using a Random Forest model.
   - Recommends medicines based on exact symptom overlap and fuzzy string matching.
   - **Popular Choice Auto-Enrichment**: Dynamically calls Groq AI to fetch the top 2 widely known medicines for the symptoms, pulling them from Google if they aren't in the DB, and pins them to the top of the results with a gold badge.

2. **Disease Search (`/api/search`)**
   - Direct search for medicines by disease (e.g., "diabetes", "lupus").
   - **Zero-Result Auto-Enrichment**: If a disease yields no results, the backend automatically uses AI to identify top medicines, scrapes Google for dosage/indications, inserts them into MongoDB, and returns them seamlessly.

3. **Medicine Comparison (`/api/compare_analysis`)**
   - Compares 2 or more medicines using an LLM to highlight differences in dosage, side effects, and warnings.

4. **Clinic Locator (`/api/places`)**
   - Proxies requests to Geoapify to find nearby clinics, hospitals, and pharmacies based on the user's location.

---

## 🛠 Deployment
For deployment instructions to platforms like Render or Railway, refer to the `deployment_guide.md` file or configure your cloud provider to run:
`pip install -r backend/requirements.txt` followed by `python main.py`.
