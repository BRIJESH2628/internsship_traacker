import csv
import hashlib
import io
import json
import os
import secrets
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from flask import Flask, Response, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
import database
import email_helper

# Load .env settings if present before reading environment variables
email_helper.load_env_file()

# Password reset links expire after 30 minutes
RESET_TOKEN_MINUTES = 30

# Allowed status values for an internship application
VALID_STATUSES = ["Applied", "Interview", "Offer", "Rejected"]

# Maximum job description length and daily AI limit per user
MAX_JOB_DESCRIPTION_LENGTH = 6000
MAX_DAILY_AI_REQUESTS = 10
GEMINI_API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models/"
GEMINI_MODELS = ["gemini-3.5-flash-lite", "gemini-3.1-flash-lite", "gemini-flash-lite-latest"]

# Create the Flask web application
flask_app = Flask(__name__)

# Set the secret key from the SECRET_KEY environment variable (or a random key for local development)
flask_app.secret_key = os.environ.get("SECRET_KEY") or os.urandom(24)

# Make sure the database tables exist when the app starts
database.create_tables()


# Return the logged-in user's id from the session, or None if nobody is logged in
def get_logged_in_user_id():
    return session.get("user_id")


# Show the main Internship Tracker page if logged in, otherwise send the user to login
@flask_app.route("/")
def home_page():
    user_id = get_logged_in_user_id()
    if user_id is None:
        return redirect(url_for("login_page"))

    user_record = database.get_user_by_id(user_id)
    if user_record is None:
        session.clear()
        return redirect(url_for("login_page"))

    try:
        return render_template(
            "index.html",
            user_email=user_record["email"],
            reminders_enabled=user_record["reminders_enabled"],
        )
    except Exception as error:
        return "Sorry, the page could not be loaded: " + str(error), 500


# Show the signup form and create a new user account when submitted
@flask_app.route("/signup", methods=["GET", "POST"])
def signup_page():
    if request.method == "POST":
        email = str(request.form.get("email", "")).strip().lower()
        password = str(request.form.get("password", ""))
        confirm_password = str(request.form.get("confirm_password", ""))

        if email == "" or "@" not in email or "." not in email:
            flash("Please enter a valid email address.")
            return render_template("signup.html")

        if len(password) < 6:
            flash("Password must be at least 6 characters long.")
            return render_template("signup.html")

        if password != confirm_password:
            flash("Passwords do not match.")
            return render_template("signup.html")

        existing_user = database.get_user_by_email(email)
        if existing_user is not None:
            flash("An account with this email already exists.")
            return render_template("signup.html")

        password_hash = generate_password_hash(password)
        new_user_id = database.create_user(email, password_hash)
        if new_user_id is None:
            flash("Could not create your account. Please try again.")
            return render_template("signup.html")

        session.clear()
        session["user_id"] = new_user_id
        return redirect(url_for("home_page"))

    return render_template("signup.html")


# Show the login form and check the user's email and password when submitted
@flask_app.route("/login", methods=["GET", "POST"])
def login_page():
    if request.method == "POST":
        email = str(request.form.get("email", "")).strip().lower()
        password = str(request.form.get("password", ""))

        user_record = database.get_user_by_email(email)
        if user_record is None or not check_password_hash(user_record["password_hash"], password):
            flash("Wrong email or password.")
            return render_template("login.html")

        session.clear()
        session["user_id"] = user_record["id"]
        return redirect(url_for("home_page"))

    return render_template("login.html")


# Clear the session to log the user out and send them to the login page
@flask_app.route("/logout")
def logout_page():
    session.clear()
    return redirect(url_for("login_page"))


# Convert a reset token into a SHA-256 hash so raw tokens are never stored in the database
def hash_reset_token(raw_token):
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


# Check whether a password reset token exists, has not been used, and has not expired
def get_valid_reset_record(raw_token):
    token_hash = hash_reset_token(raw_token)
    reset_record = database.get_password_reset_by_token_hash(token_hash)
    if reset_record is None or reset_record["used"]:
        return None
    now_utc_iso = datetime.now(timezone.utc).isoformat()
    if reset_record["expires_at"] <= now_utc_iso:
        return None
    return reset_record


# Show the Forgot Password form and email a 30-minute reset link when submitted
@flask_app.route("/forgot-password", methods=["GET", "POST"])
def forgot_password_page():
    if request.method == "POST":
        email = str(request.form.get("email", "")).strip().lower()
        if email == "" or "@" not in email or "." not in email:
            flash("Please enter a valid email address.")
            return render_template("forgot_password.html")

        user_record = database.get_user_by_email(email)
        if user_record is not None:
            raw_token = secrets.token_urlsafe(32)
            token_hash = hash_reset_token(raw_token)
            expires_at = (datetime.now(timezone.utc) + timedelta(minutes=RESET_TOKEN_MINUTES)).isoformat()
            saved_id = database.create_password_reset_token(user_record["id"], token_hash, expires_at)
            if saved_id is not None:
                reset_url = url_for("reset_password_page", token=raw_token, _external=True)
                email_body = (
                    "Hello,\n\n"
                    "Click the link below to reset your Internship Tracker password "
                    "(this link expires in 30 minutes):\n\n"
                    + reset_url
                    + "\n\nIf you did not request this, you can ignore this email."
                )
                email_helper.send_email(user_record["email"], "Internship Tracker: Reset your password", email_body)

        flash("If an account with that email exists, a reset link has been sent.", "success")
        return render_template("forgot_password.html")

    return render_template("forgot_password.html")


# Show the Reset Password form and update the password if the token is valid and not expired
@flask_app.route("/reset-password/<token>", methods=["GET", "POST"])
def reset_password_page(token):
    reset_record = get_valid_reset_record(token)
    if reset_record is None:
        flash("This password reset link is invalid or has expired.")
        return render_template("reset_password.html", token=token, token_valid=False)

    if request.method == "POST":
        password = str(request.form.get("password", ""))
        confirm_password = str(request.form.get("confirm_password", ""))

        if len(password) < 6:
            flash("Password must be at least 6 characters long.")
            return render_template("reset_password.html", token=token, token_valid=True)

        if password != confirm_password:
            flash("Passwords do not match.")
            return render_template("reset_password.html", token=token, token_valid=True)

        new_password_hash = generate_password_hash(password)
        updated = database.update_user_password(reset_record["user_id"], new_password_hash)
        if not updated:
            flash("Could not update your password. Please try again.")
            return render_template("reset_password.html", token=token, token_valid=True)

        database.mark_password_reset_used(reset_record["id"])
        flash("Your password has been updated. Please log in.", "success")
        return redirect(url_for("login_page"))

    return render_template("reset_password.html", token=token, token_valid=True)


# Toggle daily follow-up email reminders on or off for the logged-in user
@flask_app.route("/api/reminders/toggle", methods=["POST"])
def toggle_reminders():
    user_id = get_logged_in_user_id()
    if user_id is None:
        return jsonify({"error": "You must be logged in."}), 401

    user_record = database.get_user_by_id(user_id)
    if user_record is None:
        return jsonify({"error": "User not found."}), 404

    new_state = not user_record["reminders_enabled"]
    updated = database.set_user_reminders_enabled(user_id, new_state)
    if not updated:
        return jsonify({"error": "Could not update reminder setting."}), 500

    return jsonify({"reminders_enabled": new_state}), 200


# Return all applications belonging to the logged-in user as a JSON list
@flask_app.route("/api/applications", methods=["GET"])
def get_applications():
    user_id = get_logged_in_user_id()
    if user_id is None:
        return jsonify({"error": "You must be logged in."}), 401

    try:
        application_list = database.get_all_applications(user_id)
        return jsonify(application_list), 200
    except Exception as error:
        return jsonify({"error": "Could not load applications: " + str(error)}), 500


# Return True if date_text is a valid YYYY-MM-DD calendar date
def is_valid_date_string(date_text):
    if len(date_text) != 10:
        return False
    try:
        datetime.strptime(date_text, "%Y-%m-%d")
        return True
    except ValueError:
        return False


# Check the company, role, date, job link, notes, and follow-up date fields and return either (cleaned_data, None) or (None, error_message)
def validate_application_fields(request_data):
    company = str(request_data.get("company", "")).strip()
    role = str(request_data.get("role", "")).strip()
    date_applied = str(request_data.get("date", "")).strip()
    job_link = str(request_data.get("job_link", "")).strip()
    notes = str(request_data.get("notes", "")).strip()
    follow_up_date = str(request_data.get("follow_up_date", "")).strip()

    if company == "":
        return None, "Company cannot be empty."
    if role == "":
        return None, "Role cannot be empty."
    if date_applied == "":
        return None, "Date cannot be empty."
    if not is_valid_date_string(date_applied):
        return None, "Date applied must be a valid date in YYYY-MM-DD format."
    lower_job_link = job_link.lower()
    if job_link != "" and not (lower_job_link.startswith("http://") or lower_job_link.startswith("https://")):
        return None, "Job link must start with http:// or https://."
    if len(notes) > 1000:
        return None, "Notes must be 1000 characters or fewer."
    if follow_up_date != "" and not is_valid_date_string(follow_up_date):
        return None, "Follow-up date must be a valid date in YYYY-MM-DD format."

    cleaned_fields = {
        "company": company,
        "role": role,
        "date_applied": date_applied,
        "job_link": job_link,
        "notes": notes,
        "follow_up_date": follow_up_date,
    }
    return cleaned_fields, None


# Add a new application for the logged-in user after checking the fields
@flask_app.route("/api/applications", methods=["POST"])
def create_application():
    user_id = get_logged_in_user_id()
    if user_id is None:
        return jsonify({"error": "You must be logged in."}), 401

    request_data = request.get_json(silent=True)
    if request_data is None:
        return jsonify({"error": "Please send valid JSON data."}), 400

    cleaned_fields, error_message = validate_application_fields(request_data)
    if error_message is not None:
        return jsonify({"error": error_message}), 400

    status = str(request_data.get("status", "Applied")).strip()
    if status not in VALID_STATUSES:
        return jsonify({"error": "Status must be Applied, Interview, Offer, or Rejected."}), 400

    new_id = database.add_application(
        user_id,
        cleaned_fields["company"],
        cleaned_fields["role"],
        cleaned_fields["date_applied"],
        status,
        cleaned_fields["notes"],
        cleaned_fields["job_link"],
        cleaned_fields["follow_up_date"],
    )
    if new_id is None:
        return jsonify({"error": "Could not save the application to the database."}), 500

    return jsonify({"id": new_id, "message": "Application added."}), 201


# Change the company, role, date, notes, and job link of one application owned by the logged-in user
@flask_app.route("/api/applications/<int:application_id>/details", methods=["PUT"])
def update_application_details(application_id):
    user_id = get_logged_in_user_id()
    if user_id is None:
        return jsonify({"error": "You must be logged in."}), 401

    request_data = request.get_json(silent=True)
    if request_data is None:
        return jsonify({"error": "Please send valid JSON data."}), 400

    cleaned_fields, error_message = validate_application_fields(request_data)
    if error_message is not None:
        return jsonify({"error": error_message}), 400

    updated = database.update_application(
        application_id,
        user_id,
        cleaned_fields["company"],
        cleaned_fields["role"],
        cleaned_fields["date_applied"],
        cleaned_fields["notes"],
        cleaned_fields["job_link"],
        cleaned_fields["follow_up_date"],
    )
    if not updated:
        return jsonify({"error": "Application not found."}), 404

    return jsonify({"message": "Application updated."}), 200


# Change the status of one application owned by the logged-in user
@flask_app.route("/api/applications/<int:application_id>", methods=["PUT"])
def update_application(application_id):
    user_id = get_logged_in_user_id()
    if user_id is None:
        return jsonify({"error": "You must be logged in."}), 401

    request_data = request.get_json(silent=True)
    if request_data is None:
        return jsonify({"error": "Please send valid JSON data."}), 400

    new_status = str(request_data.get("status", "")).strip()
    if new_status not in VALID_STATUSES:
        return jsonify({"error": "Status must be Applied, Interview, Offer, or Rejected."}), 400

    updated = database.update_application_status(application_id, user_id, new_status)
    if not updated:
        return jsonify({"error": "Application not found."}), 404

    return jsonify({"message": "Status updated."}), 200


# Delete one application owned by the logged-in user
@flask_app.route("/api/applications/<int:application_id>", methods=["DELETE"])
def remove_application(application_id):
    user_id = get_logged_in_user_id()
    if user_id is None:
        return jsonify({"error": "You must be logged in."}), 401

    deleted = database.delete_application(application_id, user_id)
    if not deleted:
        return jsonify({"error": "Application not found."}), 404

    return jsonify({"message": "Application deleted."}), 200


# Add a leading single quote if a CSV cell starts with =, +, -, or @ so spreadsheet programs
# like Excel and Google Sheets treat it as plain text instead of running it as a formula.
def make_csv_cell_safe(cell_value):
    if cell_value is None:
        return ""
    cell_text = str(cell_value)
    if cell_text != "" and cell_text[0] in ["=", "+", "-", "@"]:
        return "'" + cell_text
    return cell_text


# Download all applications belonging to the logged-in user as a CSV file
@flask_app.route("/export.csv", methods=["GET"])
def export_csv():
    user_id = get_logged_in_user_id()
    if user_id is None:
        return redirect(url_for("login_page"))

    try:
        application_list = database.get_all_applications(user_id)
        csv_buffer = io.StringIO()
        csv_writer = csv.writer(csv_buffer)

        csv_writer.writerow(["company", "role", "date applied", "status", "job link", "notes", "follow-up date"])
        for application_item in application_list:
            csv_writer.writerow([
                make_csv_cell_safe(application_item.get("company", "")),
                make_csv_cell_safe(application_item.get("role", "")),
                make_csv_cell_safe(application_item.get("date_applied", "")),
                make_csv_cell_safe(application_item.get("status", "")),
                make_csv_cell_safe(application_item.get("job_link", "")),
                make_csv_cell_safe(application_item.get("notes", "")),
                make_csv_cell_safe(application_item.get("follow_up_date", "")),
            ])

        return Response(
            csv_buffer.getvalue(),
            mimetype="text/csv",
            headers={"Content-Disposition": "attachment; filename=internship-applications.csv"},
        )
    except Exception as error:
        return "Could not export applications: " + str(error), 500


# Show the Skills Helper page if logged in, otherwise send the user to login
@flask_app.route("/skills-helper", methods=["GET"])
def skills_helper_page():
    user_id = get_logged_in_user_id()
    if user_id is None:
        return redirect(url_for("login_page"))

    user_record = database.get_user_by_id(user_id)
    if user_record is None:
        session.clear()
        return redirect(url_for("login_page"))

    try:
        today_date = datetime.now().strftime("%Y-%m-%d")
        used_today = database.get_daily_ai_usage(user_id, today_date)
        remaining_today = MAX_DAILY_AI_REQUESTS - used_today
        if remaining_today < 0:
            remaining_today = 0
        return render_template(
            "skills_helper.html",
            user_email=user_record["email"],
            remaining_today=remaining_today,
        )
    except Exception as error:
        return "Sorry, the page could not be loaded: " + str(error), 500


# Remove markdown code fences if the AI model wrapped its JSON reply in ```json ... ```
def strip_json_code_fence(raw_text):
    cleaned_text = raw_text.strip()
    if cleaned_text.startswith("```"):
        lines = cleaned_text.splitlines()
        if len(lines) >= 2 and lines[0].startswith("```"):
            lines = lines[1:]
        if len(lines) >= 1 and lines[-1].strip() == "```":
            lines = lines[:-1]
        cleaned_text = "\n".join(lines).strip()
    return cleaned_text


# Ask the Gemini API for key skills and resume bullet points and return (result_dict, error_message)
def call_gemini_for_skills(api_key, job_description):
    prompt_text = (
        "Read the internship job description below and return ONLY valid JSON with no extra text. "
        "The JSON must have exactly two keys: "
        '"key_skills" (a list of 5 to 8 short skill names asked for in the job description) and '
        '"resume_points" (a list of 3 concise resume bullet points tailored for a student applying to this role).\n\n'
        "Job description:\n"
        + job_description
    )

    request_body = {
        "contents": [
            {
                "parts": [
                    {"text": prompt_text}
                ]
            }
        ],
        "generationConfig": {
            "responseMimeType": "application/json"
        },
    }

    encoded_body = json.dumps(request_body).encode("utf-8")
    raw_response = None
    last_error_message = "The AI service is temporarily unavailable. Please try again in a few seconds."

    # Try each backup model if one is temporarily overloaded (503/429) or times out
    for model_name in GEMINI_MODELS:
        api_url = GEMINI_API_BASE_URL + model_name + ":generateContent"
        api_request = urllib.request.Request(
            api_url,
            data=encoded_body,
            headers={
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            },
            method="POST",
        )

        try:
            response = urllib.request.urlopen(api_request, timeout=25)
            raw_response = response.read().decode("utf-8")
            break
        except urllib.error.HTTPError as error:
            if error.code == 400 or error.code == 401 or error.code == 403:
                return None, "The AI API key was rejected by the provider. Please check AI_API_KEY."
            if error.code == 503:
                last_error_message = "The AI service is temporarily experiencing high demand. Please try again in a few seconds."
                continue
            if error.code == 429:
                last_error_message = "The AI provider is busy right now. Please wait a minute and try again."
                continue
            return None, "The AI provider returned an error (status " + str(error.code) + ")."
        except urllib.error.URLError:
            return None, "Could not reach the AI provider. Check your internet connection and try again."
        except TimeoutError:
            last_error_message = "The AI request timed out. Please try again."
            continue
        except Exception as error:
            return None, "Unexpected error calling the AI provider: " + str(error)

    if raw_response is None:
        return None, last_error_message

    try:
        response_json = json.loads(raw_response)
        candidates = response_json.get("candidates", [])
        if len(candidates) == 0:
            return None, "The AI did not return any suggestions."
        parts = candidates[0].get("content", {}).get("parts", [])
        if len(parts) == 0:
            return None, "The AI response was empty."
        model_text = strip_json_code_fence(str(parts[0].get("text", "")))
        parsed_result = json.loads(model_text)
    except (ValueError, KeyError, TypeError):
        return None, "The AI returned a response that was not valid JSON. Please try again."

    if not isinstance(parsed_result, dict):
        return None, "The AI response format was not valid."

    raw_skills = parsed_result.get("key_skills")
    raw_points = parsed_result.get("resume_points")
    if not isinstance(raw_skills, list) or not isinstance(raw_points, list):
        return None, "The AI response did not include key_skills and resume_points lists."

    key_skills = []
    for skill_item in raw_skills:
        skill_text = str(skill_item).strip()
        if skill_text != "":
            key_skills.append(skill_text)

    resume_points = []
    for point_item in raw_points:
        point_text = str(point_item).strip()
        if point_text != "":
            resume_points.append(point_text)

    if len(key_skills) == 0 or len(resume_points) == 0:
        return None, "The AI returned empty suggestions. Please try again."

    return {"key_skills": key_skills, "resume_points": resume_points}, None


# Analyze a pasted job description and return key skills and resume suggestions as JSON
@flask_app.route("/api/analyze", methods=["POST"])
def analyze_job_description():
    user_id = get_logged_in_user_id()
    if user_id is None:
        return jsonify({"error": "You must be logged in."}), 401

    request_data = request.get_json(silent=True)
    if request_data is None:
        return jsonify({"error": "Please send valid JSON data."}), 400

    job_description = str(request_data.get("job_description", "")).strip()
    if job_description == "":
        return jsonify({"error": "Please paste a job description first."}), 400
    if len(job_description) > MAX_JOB_DESCRIPTION_LENGTH:
        return jsonify({"error": "Job description must be 6000 characters or fewer."}), 400

    api_key = os.environ.get("AI_API_KEY", "").strip()
    if api_key == "":
        return jsonify({"error": "AI_API_KEY is not set on the server."}), 500

    today_date = datetime.now().strftime("%Y-%m-%d")
    used_today = database.get_daily_ai_usage(user_id, today_date)
    if used_today >= MAX_DAILY_AI_REQUESTS:
        return jsonify({"error": "You have reached your daily limit of 10 AI analyses. Try again tomorrow."}), 429

    analysis_result, error_message = call_gemini_for_skills(api_key, job_description)
    if error_message is not None:
        return jsonify({"error": error_message}), 502

    database.increment_daily_ai_usage(user_id, today_date)
    remaining_today = MAX_DAILY_AI_REQUESTS - (used_today + 1)

    return jsonify({
        "key_skills": analysis_result["key_skills"],
        "resume_points": analysis_result["resume_points"],
        "remaining_today": remaining_today,
    }), 200


# Start the local web server when running this file directly
if __name__ == "__main__":
    flask_app.run(debug=True)
