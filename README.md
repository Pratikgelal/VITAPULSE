# VitaPulse — AI-Powered Smart Healthcare Assistant

> A premium, full-stack healthcare web application built with Flask, MySQL, and vanilla JS.

---

## ✨ Features

| Category | Features |
|---|---|
| **Nutrition** | Calorie Calculator (BMR/TDEE), Meal Tracker with quantity scaling, Food Database, Macro Targets, Reports & PDF Export |
| **Health Trackers** | Sleep, Mood, Weight, Workout logging with charts |
| **Wellness** | AI Workout Plan Generator, Health Risk Predictor, First Aid Guide, Medicine Checker, Healthcare Finder, Specialist Navigator |
| **AI Chat** | Groq-powered health assistant with streaming response and multi-model fallback |
| **Account** | Email/password auth, Google OAuth, Forgot Password (OTP via email), Settings (Profile / Notifications / Security tabs) |
| **Admin** | User management (edit/activate/deactivate/delete with cascade), Support messages inbox with reply, Outbreak alerts, Broadcast notifications, CSV export |

---

## 🏗 Architecture

```
Flask (MVC, Blueprints)
├── app/routes/          URL → controller dispatch
├── app/controllers/     Business logic (class-based)
├── app/models/          Raw SQL via PyMySQL (parameterized, no ORM)
├── app/templates/       Jinja2 templates (dashboard_layout, base)
├── app/static/          CSS per-feature, vanilla JS
├── app/mailer.py        SMTP email (OTP, admin alerts)
└── database/
    ├── schema.sql       Fresh install (FK constraints, all tables)
    └── migrate.py       Idempotent upgrade for existing databases
```

---

## ⚡ Quick Start

### 1. Clone & Install

```bash
git clone <repo-url>
cd AI39A_AI-Based-Smart-Healthcare-Assistant
python -m venv venv && source venv/bin/activate   # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Fill in .env — see comments inside for each variable
```

**Gmail App Password setup** (required for OTP emails):
1. Enable 2-Step Verification on your Google account
2. Go to https://myaccount.google.com/apppasswords
3. Create an App Password for "Mail" → "Other (VitaPulse)"
4. Copy the 16-character password into `MAIL_PASSWORD` in `.env`

### 3. Database

**Fresh install:**
```bash
mysql -u root -p < database/schema.sql
or
Get-Content database/schema.sql | mysql -u root -p vitapulse_db
```

**Upgrade existing install:**
```bash
python database/migrate.py
```

### 4. Run

```bash
python run.py
# → http://localhost:5000
```

---

## 🔐 Forgot Password Flow

1. User clicks "Forgot password?" on login page
2. Enters email → server generates cryptographically random 6-digit OTP, hashes it (SHA-256), stores in `password_resets` table
3. OTP emailed via configured SMTP with 2-minute expiry countdown on screen
4. User enters OTP → server verifies hash → marks record as verified
5. New password form appears → password changed in DB → confirmation email sent
6. Old password no longer works immediately

---

## 🗄 Database Tables (18 total)

`users`, `calorie_logs`, `meals` (with `quantity` column), `custom_foods`, `macro_targets`, `bmi_records`, `sleep_logs`, `mood_logs`, `weight_logs`, `workouts`, `notifications`, `medicines`, `medicine_logs`, `health_expenses`, `support_messages`, `outbreak_alerts`, `site_settings`, **`password_resets`** (new)

All child tables have `FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE`.

---

## 🧪 Tests

```bash
pytest tests/ -v
# 32 tests covering: password hashing, OTP generation, strength validation,
# email validation, and meal quantity scaling
```

---

## 📁 Key Files Changed in This Release

| File | Change |
|---|---|
| `app/mailer.py` | **NEW** — SMTP mailer (OTP, admin alerts) |
| `app/models/password_reset.py` | **NEW** — OTP storage with hashed codes |
| `database/migrate.py` | **NEW** — Idempotent schema upgrader |
| `database/schema.sql` | Added: FK constraints, `quantity` col, `notify_enabled` col, `password_resets` table |
| `app/controllers/auth_controller.py` | Full OTP forgot-password flow (replaces broken stub) |
| `app/controllers/profile_controller.py` | Unified settings (fixes gender/goal reset bug) |
| `app/routes/profile_routes.py` | Unified settings routes + legacy aliases |
| `app/templates/settings.html` | Premium 3-tab Settings page (Profile/Notifications/Security) |
| `app/controllers/nutrition_controller.py` | Meal quantity scaling |
| `app/models/meal.py` | `add()` updated for quantity |
| `app/models/notification.py` | `create()` gates on `notify_enabled` |
| `app/models/user.py` | `update_notifications()` added |
| `app/controllers/wellness_controller.py` | Admin email alert on support messages |
| `app/controllers/admin_controller.py` | CSV export + broadcast notifications |
| `app/static/css/dashboard.css` | Duplicate CSS blocks removed (notify×3→1, qa-btn×2→1), sidebar spacing |
| `app/static/css/landing.css` | Contact icon bug fixed (one unified flex layout) |
| `app/static/js/main.js` | Sidebar scroll preservation, working search |
| `.env.example` | Full mail config documented |
| `README.md` | This file |

---

## 📝 Environment Variables

| Variable | Description |
|---|---|
| `SECRET_KEY` | Flask session signing key — use a long random string in production |
| `DB_HOST / DB_PORT / DB_USER / DB_PASSWORD / DB_NAME` | MySQL connection |
| `GOOGLE_CLIENT_ID / GOOGLE_CLIENT_SECRET / GOOGLE_REDIRECT_URI` | Google OAuth (optional) |
| `GROQ_API_KEY` | Groq AI chat (optional — chat gracefully disabled if absent) |
| `MAIL_SERVER` | SMTP server (`smtp.gmail.com` for Gmail) |
| `MAIL_PORT` | `587` (TLS) or `465` (SSL) |
| `MAIL_USE_TLS` | `True` for port 587, `False` for port 465 |
| `MAIL_USERNAME` | Your email address |
| `MAIL_PASSWORD` | Gmail App Password (16 chars, NOT your regular password) |
| `MAIL_DEFAULT_SENDER` | From address on outgoing emails |
| `ADMIN_EMAIL` | Where new contact/support message alerts are sent |
