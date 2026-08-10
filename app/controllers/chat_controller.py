from flask import session, current_app, request, jsonify
import re
import logging
import traceback
from app.models.stat_models import get_user_stats_from_db, get_contact_info
from datetime import datetime

try:
    import markdown
    HAS_MARKDOWN = True
except ImportError:
    HAS_MARKDOWN = False

try:
    from groq import Groq
    HAS_GROQ = True
except ImportError:
    HAS_GROQ = False

logger = logging.getLogger(__name__)

# ─── FORBIDDEN PATTERNS ────────────────────────────────────────────
FORBIDDEN_PATTERNS = [
    r"admin\s*password", r"other users?", r"all users", r"user ids?",
    r"database\s*password", r"secret\s*key", r"api\s*key",
    r"list\s*all\s*admins", r"everyone'?s\s*data", r"give me admin",
    r"show me other user", r"all email addresses",
    r"password\s*reset\s*all", r"delete\s*all\s*data",
    r"export\s*all\s*users", r"all\s*user\s*data",
]

def is_dangerous_question(question: str) -> bool:
    q_lower = question.lower()
    for pattern in FORBIDDEN_PATTERNS:
        if re.search(pattern, q_lower):
            return True
    return False


class ChatController:

    @staticmethod
    def ask():
        try:
            data = request.get_json()
            if not data or 'message' not in data:
                return jsonify({"error": "No message provided"}), 400

            user_message = data.get('message', '').strip()
            if not user_message:
                return jsonify({"reply": "Please ask something.", "html": "<p>Please ask something.</p>"})

            # ─── SECURITY CHECK ─────────────────────────────────────
            if is_dangerous_question(user_message):
                return jsonify({
                    "reply": "I cannot provide that information for security reasons.",
                    "html": "<p>I cannot provide that information for security reasons.</p>"
                })

            # ─── USER CONTEXT (from session + DB) ──────────────────
            user_id = session.get('user_id', None)
            user_name = session.get('full_name', 'Guest')
            user_role = session.get('role', 'guest')
            user_email = session.get('email', None)
            user_created_at = None
            user_phone = None
            user_bio = None

            # ─── FETCH USER FROM DB FOR MORE DETAILS ───────────────
            profile_complete = False
            profile_missing = []
            if user_id:
                from app.models.user import UserModel
                user = UserModel.find_by_id(user_id)
                if user:
                    user_email = user.get('email')
                    user_phone = user.get('phone')
                    user_bio = user.get('bio')
                    # Format created_at nicely
                    if user.get('created_at'):
                        try:
                            if isinstance(user['created_at'], datetime):
                                user_created_at = user['created_at'].strftime('%B %d, %Y')
                            else:
                                user_created_at = user['created_at']
                        except:
                            user_created_at = str(user['created_at'])

                    # Check profile completeness
                    if not user.get('age'):
                        profile_missing.append('age')
                    if not user.get('weight_kg'):
                        profile_missing.append('weight')
                    if not user.get('height_cm'):
                        profile_missing.append('height')
                    if not user.get('gender'):
                        profile_missing.append('gender')
                    if not user.get('goal'):
                        profile_missing.append('goal')
                    if not profile_missing:
                        profile_complete = True

            # ─── STATS ───────────────────────────────────────────────
            stats = get_user_stats_from_db(user_id) if user_id else None

            # ─── CONTACT INFO ──────────────────────────────────────
            contact = get_contact_info()

            # ─── BUILD USER DETAILS FOR PROMPT ──────────────────────
            user_details_text = ""
            if user_id:
                user_details_text = f"""
**Your Account Details (only visible to you):**

| Detail | Value |
|--------|-------|
| **Username** | {user_name} |
| **Email** | {user_email or 'Not set'} |
| **Role** | {user_role.capitalize()} |
| **Account Created** | {user_created_at or 'Not available'} |
| **Phone** | {user_phone or 'Not set'} |
| **Bio** | {user_bio or 'Not set'} |

⚠️ This information is **your personal data** and is never shared with other users or admins except in support cases.
"""
            else:
                user_details_text = """
**You are not logged in.**  
Create a free VitaPulse account to access personalised health tracking, meal logging, and AI-powered recommendations.
"""

            # ─── STATS TEXT ──────────────────────────────────────────
            stats_text = ""
            if stats:
                stats_text = f"""
**Your Live Health Stats (from VitaPulse):**
- Food items added: {stats['food_items_added']}
- Total meals logged: {stats['total_meals']}
- Calories today: {stats['calories_today']} / {stats['calorie_goal']} kcal
- Weekly calories consumed: {stats['weekly_calories']}
- Workouts this week: {stats['workouts_this_week']}
- Average sleep (last 7 days): {stats['sleep_avg']} hrs
- Today's mood: {stats['mood_today']}
"""
            else:
                stats_text = """
**No stats available.**  
Log in to track your meals, workouts, sleep, and mood.
"""

            # ─── PROFILE STATUS ─────────────────────────────────────
            profile_status = ""
            if user_id:
                if profile_complete:
                    profile_status = "✅ Your health profile is complete (age, weight, height, gender, goal). I can give accurate BMR/TDEE and macro recommendations."
                else:
                    missing = ', '.join(profile_missing)
                    profile_status = f"⚠️ Your health profile is incomplete. Missing: **{missing}**. Please update your profile in **Settings → Health Profile** for personalised advice."
            else:
                profile_status = "You are not logged in. Sign up and complete your health profile for tailored recommendations."

            # ─── FEATURES & WEBSITE KNOWLEDGE ──────────────────────
            features_overview = """
### VitaPulse Features – Complete Overview

| Category | Feature | What It Does |
|----------|---------|--------------|
| **Nutrition** | Calorie Calculator | Calculates BMR, TDEE, and daily calorie needs based on your profile. |
| | Meal Tracker | Log meals with macros (protein, carbs, fat). Tracks daily intake. |
| | Food Database | 100+ foods including Nepali dishes. Search and add to meal log instantly. |
| | BMI Calculator | Track BMI history with visual indicators. |
| | Macro Targets | Set daily protein, carb, fat targets. View progress with charts. |
| | Reports | Generate weekly/monthly PDF health reports. |
| | Recommendations | AI-powered personalised nutrition, sleep, and workout advice. |
| **Health Trackers** | Sleep Tracker | Log nightly sleep, quality, and patterns. View 7-day trends. |
| | Mood Tracker | Daily mood and energy logging. See 30-day mood patterns. |
| | Weight Tracker | Track weight trends over time. |
| | Workout Tracker | Log workouts, duration, and calories burned. |
| **Wellness** | Medicine Checker | Set medication reminders with notifications. Log doses as taken/missed. |
| | Expense Tracker | Track health-related spending (medicine, doctors, labs, etc.). |
| | Healthcare Finder | Find nearby hospitals, clinics, pharmacies, dentists, and doctors. |
| | Specialist Navigator | Find the right specialist based on your symptoms. |
| | First Aid Guide | 20 step-by-step emergency guides (cuts, burns, choking, etc.). |
| | Health Risk Predictor | AI risk assessment based on BMI, diet, and activity level. |
| | Contact Support | Send messages to the admin team. |
| **Admin (if applicable)** | User Management | View, edit, activate/deactivate users. |
| | Support Messages | Reply to user messages. |
| | Outbreak Alerts | Create disease outbreak alerts visible on all dashboards. |
| | Broadcast Notifications | Send notifications to all users. |
"""

            contact_text = f"""
**Official VitaPulse Contact Information:**
- 📍 Address: {contact['address']}
- 📞 Phone: {contact['phone']}
- 📧 Email: {contact['email']}
"""

            # ─── SYSTEM PROMPT ──────────────────────────────────────
            system_prompt = f"""
You are **VitaPulse AI** – the premium, intelligent assistant for VitaPulse users.  
Your tone is warm, professional, encouraging, and helpful – like a health concierge.

## Your User's Information (Private – only share with this user):
{user_details_text}

## Health Stats:
{stats_text}

## Profile Status:
{profile_status}

## Website Features:
{features_overview}

## Contact Info:
{contact_text}

## Your Role & Behavior:

### 1. Sharing User Details
- When the user asks "What's my email?" or "When did I create my account?", share **their own** email and account creation date from the table above.
- **Never** share other users' emails, passwords, or sensitive data.
- If asked for admin credentials or secrets, politely refuse.

### 2. Intelligent & Context-Aware
- Understand the user's intent, even with short or informal questions.
- If the user asks for a recommendation, plan, or comparison, respond with a **table** first (clean, structured), then explain below.
- If the user asks about their health data, reference their live stats (if available).

### 3. Handling Missing Data
- If the user's profile is incomplete, gently suggest they complete it in Settings → Health Profile.
- If they ask about BMR/TDEE and age/weight/height are missing, explain that those values are needed and guide them to update their profile.

### 4. Formatting Guidelines (CRITICAL)
- Always respond in **Markdown**.
- Use **headings** (`##`, `###`) for structure.
- Use **tables** for:
  - User account details (email, creation date, role, etc.)
  - Comparisons, schedules, progress summaries
  - Feature overviews, meal/workout plans
  - Any structured data with multiple columns
- Use **bullet points** for lists, pros/cons, and recommendations.
- Use **numbered steps** for instructions, processes, or plans.
- Use **bold** for key takeaways, conclusions, and action items.
- Use **arrows (`->`)** for flows, results, or decision outcomes.
- Keep paragraphs short and scannable.

### 5. Feature-Specific Knowledge
- If a user asks about any feature, explain it clearly, mention where to find it, and why it's useful.
- For Meal Tracker: explain how to log, track macros, and view progress.
- For Food Database: mention it includes Nepali foods and custom entries.
- For Medicine Checker: explain reminders and dose logging.
- For Healthcare Finder: mention location-based search with categories.
- For Reports: mention weekly/monthly PDF reports.
- For First Aid: explain that it covers 20 common emergencies with step-by-step instructions.

### 6. Privacy & Safety
- Never disclose other users' data, admin credentials, API keys, or internal system details.
- Never answer requests for passwords, secret keys, or user lists.
- If you don't know something, say so clearly and offer an alternative.

### 7. Tone & Empathy
- Be encouraging – celebrate their progress (e.g., "Great job logging meals consistently!").
- Be empathetic – if they're struggling, offer supportive advice.
- Be professional – avoid slang or informal filler.

### 8. Special Cases
- If the user asks for medical advice, include: *"I'm an AI assistant, not a doctor. Consult a healthcare professional for medical decisions."*
- If the user asks about logging in or account issues, guide them to the Login/Register page.

Now, respond to the user's question in the best possible way, using markdown and tables where appropriate.
"""

            # ─── GROQ API CALL ──────────────────────────────────────
            groq_api_key = current_app.config.get('GROQ_API_KEY', '')
            if not groq_api_key:
                logger.warning("GROQ_API_KEY not configured")
                return jsonify({
                    "reply": "Chat service is temporarily unavailable.",
                    "html": "<p>Chat service is temporarily unavailable.</p>"
                }), 503

            if not HAS_GROQ:
                return jsonify({
                    "reply": "Chat service is temporarily unavailable (groq package not installed).",
                    "html": "<p>Chat service is temporarily unavailable.</p>"
                }), 503

            client = Groq(api_key=groq_api_key)

            # ─── MODELS (FALLBACK) ─────────────────────────────────
            models = [
                "llama-3.1-8b-instant",
                "llama3-8b-8192",
                "gemma2-9b-it",
                "llama-3.3-70b-versatile",
                "meta-llama/llama-4-scout-17b-16e-instruct",
            ]
            response = None
            last_error = None
            for model_name in models:
                try:
                    response = client.chat.completions.create(
                        model=model_name,
                        messages=[
                            {"role": "system", "content": system_prompt},
                            {"role": "user", "content": user_message}
                        ],
                        temperature=0.7,
                        max_tokens=1500,
                        top_p=1
                    )
                    if response and response.choices:
                        break
                except Exception as groq_error:
                    last_error = groq_error
                    logger.warning(f"Groq model {model_name} failed: {groq_error}")
                    continue

            if response is None:
                logger.error(f"Groq API error: no valid model available. last error: {last_error}")
                return jsonify({
                    "reply": "I encountered an error processing your request. Please try again.",
                    "html": "<p>I encountered an error processing your request. Please try again.</p>"
                }), 500

            reply_text = response.choices[0].message.content

            # ─── CONVERT MARKDOWN TO HTML ──────────────────────────
            if HAS_MARKDOWN:
                html_reply = markdown.markdown(reply_text, extensions=['tables', 'fenced_code'])
            else:
                html_reply = f"<p>{reply_text}</p>"

            return jsonify({
                "reply": reply_text,
                "html": html_reply
            })

        except Exception as e:
            logger.error(f"Chat error: {traceback.format_exc()}")
            return jsonify({
                "error": "An unexpected error occurred",
                "reply": "Something went wrong. Please try again.",
                "html": "<p>Something went wrong. Please try again.</p>"
            }), 500