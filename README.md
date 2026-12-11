# Fasal Junction — Direct Farmer-to-Consumer Marketplace

**Fasal Junction** is a production-style Farmer-to-Consumer & Bulk Buyer marketplace built to eliminate unnecessary agricultural intermediaries, maximize farmer income (98% direct payout), and bring full price transparency to Indian consumers.

---

## Technology Stack
- **Backend:** Python Flask, SQLAlchemy ORM (SQLite by default, MySQL-ready via `DATABASE_URL`)
- **Frontend:** HTML5, CSS3, JavaScript, Bootstrap 5, Font Awesome 6
- **Analytics & Maps:** Chart.js 4, Leaflet + OpenStreetMap
- **Security:** Session-based authentication, Werkzeug password hashing, CSRF token protection, role-based access control (`farmer`, `buyer`, `admin`), Pillow image validation/resizing

---

## Roles & Features

### 1. Farmer (`/farmer/*`)
- Register/Login with Farm Name, Acreage, Location, and interactive Leaflet farm pin picker
- Analytics Dashboard with KPIs & Chart.js 14-day earnings and order status breakdown
- Add, Edit, Toggle visibility, and Delete agricultural produce with image uploads & Mandi price comparison
- Bulk HoReCa discount tiers (`min_bulk_qty` + `bulk_price`)
- View incoming orders with full customer contact & delivery details
- Accept / Reject orders (auto-restores inventory on rejection) & advance status (`Accepted → Packed → Dispatched → Delivered`)

### 2. Consumer / Bulk Buyer (`/marketplace`, `/buyer/*`)
- Register as Household Consumer or Bulk Buyer (HoReCa / Wholesaler)
- Browse, search by name, filter by category, price range, location, organic certification, and bulk discounts
- View product details with Farm-Gate vs Traditional Mandi price breakdown & Leaflet origin map
- Add to cart, update quantities, automatic bulk discount calculation, and direct checkout
- Step-by-step live order tracking, cancel pending orders, and printable invoices

### 3. Admin (`/admin/*`)
- Control Center with GMV, Direct Farmer Payouts, Buyer Savings, Chart.js analytics, and national Leaflet supply map
- Verify / Unverify farmers and activate / suspend accounts
- Moderate marketplace produce listings & monitor all orders
- Manage Mandi vs Farm-Gate price benchmarks

---

## Quick Start (Local Development)

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python app.py
```

Open `http://127.0.0.1:5000` in your browser.

---

## Pre-Seeded Demo Accounts (Also available as 1-Click Buttons on `/auth/login`)

| Role | Email | Password |
| :--- | :--- | :--- |
| **Farmer** | `rajeshwar@farm.in` | `Farmer@123` |
| **Consumer Buyer** | `ananya@buyer.in` | `Buyer@123` |
| **Bulk HoReCa Buyer** | `vikram@bulkbuyer.in` | `Buyer@123` |
| **Admin** | `admin@fasaljunction.in` | `Admin@123` |

---

## Migrating from SQLite to MySQL

1. Create a MySQL database:
   ```sql
   CREATE DATABASE fasal_junction_db CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```
2. Copy `.env.example` to `.env` and set `DATABASE_URL`:
   ```env
   DATABASE_URL=mysql+pymysql://username:password@localhost:3306/fasal_junction_db?charset=utf8mb4
   ```
3. Run `python app.py` — SQLAlchemy automatically creates all tables with explicit column lengths and seeds initial data.
