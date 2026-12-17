import os
from datetime import datetime
from flask import Flask, flash, jsonify, redirect, render_template, request, session, url_for
from werkzeug.security import check_password_hash, generate_password_hash
import database

# Allowed status values for an internship application
VALID_STATUSES = ["Applied", "Interview", "Offer", "Rejected"]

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
        return render_template("index.html", user_email=user_record["email"])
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
    if job_link != "" and not (job_link.startswith("http://") or job_link.startswith("https://")):
        return None, "Job link must start with http:// or https://."
    if len(notes) > 1000:
        return None, "Notes must be 1000 characters or fewer."
    if follow_up_date != "":
        if len(follow_up_date) != 10:
            return None, "Follow-up date must be in YYYY-MM-DD format."
        try:
            datetime.strptime(follow_up_date, "%Y-%m-%d")
        except ValueError:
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


# Start the local web server when running this file directly
if __name__ == "__main__":
    flask_app.run(debug=True)
