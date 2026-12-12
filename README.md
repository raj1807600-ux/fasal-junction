# Fasal Junction — AI-Powered Farm-to-Consumer Marketplace

**Fasal Junction** (Smart India Hackathon 2026 • SIH26033) is a full-stack Farmer-to-Consumer & Bulk Buyer platform built with Flask, SQLAlchemy, Bootstrap 5, Chart.js, Leaflet, and scikit-learn ML models to eliminate unnecessary middlemen and ensure transparent pricing.

---

## Technology Stack
- **Backend:** Python Flask, SQLAlchemy ORM (SQLite by default, MySQL-ready via `DATABASE_URL`)
- **AI & ML:** `scikit-learn` (`RandomForestClassifier`, `GradientBoostingRegressor`), `NumPy`, `Pillow` computer-vision feature extraction, optional Google Gemini LLM
- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5, Font Awesome 6, Light/Dark mode
- **Analytics & Maps:** Chart.js 4, Leaflet + OpenStreetMap
- **Security:** Session-based auth, Werkzeug password hashing, CSRF token validation, role-based access control (`farmer`, `buyer`, `admin`), validated uploads

---

## Core Modules & Portals

### 1. Fasal AI Hub (`/fasal-ai`)
- **Onion Quality Detection:** Upload an onion image to extract visual pixel features (color richness, blemish/dark-spot ratio, surface uniformity, edge sharpness) and classify quality grade with computed model confidence.
- **AI Mandi Price Prediction:** `scikit-learn` Gradient Boosting regression model trained on seasonal Indian commodity series + live platform benchmarks.
- **Crop Demand & Farmer Insights:** Real-time order-to-stock demand scoring + smart pricing guidance.
- **Fasal AI Assistant:** Interactive buyer chatbot grounded in live database catalog & prices.

### 2. Farmer Portal (`/farmer/*` & `/auth/login/farmer`)
- Farm registration with interactive Leaflet map pin picker
- Earnings analytics, crop demand insights, and smart pricing suggestions
- Produce CRUD with image uploads, harvest date, quality grade, bulk tiers, and stock updates
- Incoming order management (Accept/Reject + `Packed → Dispatched → Delivered` progression)

### 3. Buyer & Marketplace (`/marketplace`, `/compare`, `/buyer/*`, `/track-order`)
- Search, multi-criteria filtering, harvest date & estimated delivery info, and side-by-side product comparison
- Verified buyer ratings & reviews
- Cart with automatic bulk discounts, direct per-farmer checkout, order history, invoices, and public order tracking

### 4. Admin Control Center (`/admin/*` & `/auth/login/admin`)
- Platform GMV, payouts, savings analytics, and national farm network map
- Farmer verification workflow, user management, product moderation, and benchmark pricing

---

## Quick Start (Local Development)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
copy .env.example .env
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

---

## Security & Demo Configuration
- Copy `.env.example` to `.env` and set strong values for `SECRET_KEY`, `ADMIN_PASSWORD`, `DEMO_FARMER_PASSWORD`, and `DEMO_BUYER_PASSWORD` before deploying publicly.
- **Never commit `.env` or reusable production/admin passwords to version control.**
- When `ENABLE_DEMO_MODE=1`, Farmer and Buyer portals expose secure server-side **DEMO DATA** quick-access buttons (`/auth/demo-login/<preset>`) without exposing passwords in client HTML/JS. Admin access always requires direct credential entry.

---

## Migrating from SQLite to MySQL

1. Create a MySQL database:
   ```sql
   CREATE DATABASE fasal_junction_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
2. Set `DATABASE_URL` in `.env`:
   ```env
   DATABASE_URL=mysql+pymysql://username:password@localhost:3306/fasal_junction_db?charset=utf8mb4
   ```
3. Run `python app.py` (or `gunicorn wsgi:app`).
