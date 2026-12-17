import json
import os
import sys
import urllib.request
from datetime import datetime

# Allow importing app and database from the parent project folder
PROJECT_FOLDER = os.path.dirname(os.path.dirname(__file__))
if PROJECT_FOLDER not in sys.path:
    sys.path.insert(0, PROJECT_FOLDER)

import database
import email_helper
import send_reminders
from app import flask_app


# Set up Flask's test client using a temporary database file so real tracker.db is never touched
def create_test_client(temporary_folder):
    temporary_database_path = os.path.join(str(temporary_folder), "test_tracker.db")
    database.DATABASE_PATH = temporary_database_path
    database.create_tables()
    flask_app.config["TESTING"] = True
    return flask_app.test_client()


# Helper function to sign up a user through the /signup route
def sign_up_user(test_client, email, password):
    return test_client.post(
        "/signup",
        data={
            "email": email,
            "password": password,
            "confirm_password": password,
        },
        follow_redirects=True,
    )


# Helper function to log in a user through the /login route
def log_in_user(test_client, email, password):
    return test_client.post(
        "/login",
        data={
            "email": email,
            "password": password,
        },
        follow_redirects=True,
    )


# Test 1: Signing up with valid details creates an account and opens the main tracker page
def test_signup_works(tmp_path):
    test_client = create_test_client(tmp_path)
    response = sign_up_user(test_client, "student1@example.com", "secret123")
    page_text = response.get_data(as_text=True)

    assert response.status_code == 200
    assert "student1@example.com" in page_text
    assert "Your internship search" in page_text


# Test 2: Signing up twice with the same email shows an error and rejects the second attempt
def test_duplicate_signup_is_rejected(tmp_path):
    test_client = create_test_client(tmp_path)
    sign_up_user(test_client, "student1@example.com", "secret123")
    test_client.get("/logout")

    second_response = sign_up_user(test_client, "student1@example.com", "secret123")
    page_text = second_response.get_data(as_text=True)

    assert second_response.status_code == 200
    assert "An account with this email already exists." in page_text


# Test 3: Logging in with a wrong password is rejected with a clear error message
def test_login_with_wrong_password_is_rejected(tmp_path):
    test_client = create_test_client(tmp_path)
    sign_up_user(test_client, "student1@example.com", "secret123")
    test_client.get("/logout")

    login_response = log_in_user(test_client, "student1@example.com", "wrongpass")
    page_text = login_response.get_data(as_text=True)

    assert login_response.status_code == 200
    assert "Wrong email or password." in page_text


# Test 4: The applications API returns 401 when nobody is logged in
def test_api_returns_401_when_logged_out(tmp_path):
    test_client = create_test_client(tmp_path)
    response = test_client.get("/api/applications")
    response_data = response.get_json()

    assert response.status_code == 401
    assert response_data["error"] == "You must be logged in."


# Test 5: Adding a valid application saves it and returns it when fetching the list
def test_adding_application_works(tmp_path):
    test_client = create_test_client(tmp_path)
    sign_up_user(test_client, "student1@example.com", "secret123")

    create_response = test_client.post(
        "/api/applications",
        json={
            "company": "Infosys",
            "role": "Python Intern",
            "date": "2026-12-17",
            "status": "Applied",
        },
    )
    assert create_response.status_code == 201

    list_response = test_client.get("/api/applications")
    application_list = list_response.get_json()

    assert list_response.status_code == 200
    assert len(application_list) == 1
    assert application_list[0]["company"] == "Infosys"
    assert application_list[0]["role"] == "Python Intern"


# Test 6: User B cannot see any applications created by User A
def test_user_b_cannot_see_user_a_applications(tmp_path):
    test_client = create_test_client(tmp_path)
    sign_up_user(test_client, "usera@example.com", "secret123")
    test_client.post(
        "/api/applications",
        json={
            "company": "Cloudly",
            "role": "Backend Intern",
            "date": "2026-12-17",
            "status": "Applied",
        },
    )
    test_client.get("/logout")

    sign_up_user(test_client, "userb@example.com", "secret456")
    list_response = test_client.get("/api/applications")
    application_list = list_response.get_json()

    assert list_response.status_code == 200
    assert application_list == []


# Test 7: User B cannot delete User A's application and gets 404
def test_user_b_cannot_delete_user_a_application(tmp_path):
    test_client = create_test_client(tmp_path)
    sign_up_user(test_client, "usera@example.com", "secret123")
    create_response = test_client.post(
        "/api/applications",
        json={
            "company": "DataWorks",
            "role": "Data Intern",
            "date": "2026-12-17",
            "status": "Interview",
        },
    )
    user_a_application_id = create_response.get_json()["id"]
    test_client.get("/logout")

    sign_up_user(test_client, "userb@example.com", "secret456")
    delete_response = test_client.delete("/api/applications/" + str(user_a_application_id))

    assert delete_response.status_code == 404

    test_client.get("/logout")
    log_in_user(test_client, "usera@example.com", "secret123")
    user_a_list = test_client.get("/api/applications").get_json()
    assert len(user_a_list) == 1


# Test 8: Sending an invalid status value is rejected with status code 400
def test_invalid_status_is_rejected(tmp_path):
    test_client = create_test_client(tmp_path)
    sign_up_user(test_client, "student1@example.com", "secret123")

    create_response = test_client.post(
        "/api/applications",
        json={
            "company": "PixelForge",
            "role": "Frontend Intern",
            "date": "2026-12-17",
            "status": "Ghosted",
        },
    )
    response_data = create_response.get_json()

    assert create_response.status_code == 400
    assert "Status must be" in response_data["error"]


# Test 9: Empty text, over-6000-character text, and missing API key all return clear errors on /api/analyze
def test_analyze_validation_and_missing_key(tmp_path, monkeypatch):
    test_client = create_test_client(tmp_path)
    sign_up_user(test_client, "student1@example.com", "secret123")

    empty_response = test_client.post("/api/analyze", json={"job_description": "   "})
    assert empty_response.status_code == 400
    assert "Please paste" in empty_response.get_json()["error"]

    long_text = "a" * 6001
    long_response = test_client.post("/api/analyze", json={"job_description": long_text})
    assert long_response.status_code == 400
    assert "6000" in long_response.get_json()["error"]

    monkeypatch.delenv("AI_API_KEY", raising=False)
    no_key_response = test_client.post("/api/analyze", json={"job_description": "Python intern needed"})
    assert no_key_response.status_code == 500
    assert "AI_API_KEY" in no_key_response.get_json()["error"]


# Helper class to simulate an HTTP response from the Gemini API during tests
class FakeGeminiResponse:
    def __init__(self, payload_text):
        self.payload_text = payload_text

    def read(self):
        return self.payload_text.encode("utf-8")


# Test 10: Valid /api/analyze call returns parsed skills and enforces the 10-per-day limit
def test_analyze_success_and_daily_limit(tmp_path, monkeypatch):
    test_client = create_test_client(tmp_path)
    sign_up_user(test_client, "student1@example.com", "secret123")
    monkeypatch.setenv("AI_API_KEY", "fake-test-key")

    fake_model_json = json.dumps({
        "key_skills": ["Python", "Flask", "SQL", "Git", "REST APIs"],
        "resume_points": [
            "Built a full-stack web app with Python and Flask.",
            "Designed relational database queries in SQLite.",
            "Wrote automated tests to verify API security.",
        ],
    })
    fake_api_payload = json.dumps({
        "candidates": [
            {"content": {"parts": [{"text": fake_model_json}]}}
        ]
    })

    def fake_urlopen(api_request, timeout=25):
        return FakeGeminiResponse(fake_api_payload)

    monkeypatch.setattr(urllib.request, "urlopen", fake_urlopen)

    for attempt_number in range(10):
        ok_response = test_client.post(
            "/api/analyze",
            json={"job_description": "Looking for a Python and Flask intern."},
        )
        assert ok_response.status_code == 200
        response_data = ok_response.get_json()
        assert len(response_data["key_skills"]) == 5
        assert len(response_data["resume_points"]) == 3

    blocked_response = test_client.post(
        "/api/analyze",
        json={"job_description": "Looking for a Python and Flask intern."},
    )
    assert blocked_response.status_code == 429
    assert "daily limit" in blocked_response.get_json()["error"].lower()


# Test 11: Password reset generates a single-use expiring token, updates the password, and rejects reuse
def test_password_reset_flow_and_expiration(tmp_path, monkeypatch):
    test_client = create_test_client(tmp_path)
    sign_up_user(test_client, "resetuser@example.com", "oldpass123")
    test_client.get("/logout")

    captured_emails = []

    def fake_send_email(recipient_email, subject, body_text):
        captured_emails.append({"to": recipient_email, "subject": subject, "body": body_text})
        return True, "Email sent."

    monkeypatch.setattr(email_helper, "send_email", fake_send_email)

    forgot_response = test_client.post("/forgot-password", data={"email": "resetuser@example.com"})
    assert forgot_response.status_code == 200
    assert len(captured_emails) == 1

    body_lines = captured_emails[0]["body"].splitlines()
    reset_url = ""
    for line in body_lines:
        if "/reset-password/" in line:
            reset_url = line.strip()
    token = reset_url.split("/reset-password/")[-1]
    assert token != ""

    reset_response = test_client.post(
        "/reset-password/" + token,
        data={"password": "newpass456", "confirm_password": "newpass456"},
        follow_redirects=True,
    )
    assert reset_response.status_code == 200
    assert "Your password has been updated" in reset_response.get_data(as_text=True)

    old_login = log_in_user(test_client, "resetuser@example.com", "oldpass123")
    assert "Wrong email or password." in old_login.get_data(as_text=True)

    new_login = log_in_user(test_client, "resetuser@example.com", "newpass456")
    assert "resetuser@example.com" in new_login.get_data(as_text=True)

    reuse_response = test_client.get("/reset-password/" + token)
    assert "invalid or has expired" in reuse_response.get_data(as_text=True)


# Test 12: Daily reminders email due applications once per day and can be toggled on/off
def test_daily_reminders_and_toggle(tmp_path, monkeypatch):
    test_client = create_test_client(tmp_path)

    logged_out_toggle = test_client.post("/api/reminders/toggle")
    assert logged_out_toggle.status_code == 401

    sign_up_user(test_client, "remindme@example.com", "secret123")
    today_str = datetime.now().strftime("%Y-%m-%d")

    test_client.post(
        "/api/applications",
        json={
            "company": "DueCo",
            "role": "Python Intern",
            "date": today_str,
            "follow_up_date": today_str,
            "status": "Applied",
        },
    )
    test_client.post(
        "/api/applications",
        json={
            "company": "RejectedCo",
            "role": "Web Intern",
            "date": today_str,
            "follow_up_date": today_str,
            "status": "Rejected",
        },
    )

    sent_emails = []

    def fake_send_email(recipient_email, subject, body_text):
        sent_emails.append({"to": recipient_email, "subject": subject, "body": body_text})
        return True, "Email sent."

    monkeypatch.setattr(email_helper, "send_email", fake_send_email)

    first_run_count = send_reminders.send_daily_reminders()
    assert first_run_count == 1
    assert len(sent_emails) == 1
    assert "DueCo" in sent_emails[0]["body"]
    assert "RejectedCo" not in sent_emails[0]["body"]

    second_run_count = send_reminders.send_daily_reminders()
    assert second_run_count == 0
    assert len(sent_emails) == 1

    off_response = test_client.post("/api/reminders/toggle")
    assert off_response.status_code == 200
    assert off_response.get_json()["reminders_enabled"] is False

    on_response = test_client.post("/api/reminders/toggle")
    assert on_response.status_code == 200
    assert on_response.get_json()["reminders_enabled"] is True


# Test 13: Editing application details validates inputs, accepts uppercase HTTPS links, and isolates users
def test_edit_application_details_and_isolation(tmp_path):
    test_client = create_test_client(tmp_path)
    sign_up_user(test_client, "editora@example.com", "secret123")

    create_response = test_client.post(
        "/api/applications",
        json={
            "company": "OldName",
            "role": "Intern",
            "date": "2026-12-10",
            "status": "Applied",
        },
    )
    app_id = create_response.get_json()["id"]

    bad_date_response = test_client.put(
        "/api/applications/" + str(app_id) + "/details",
        json={"company": "NewName", "role": "Intern", "date": "10-12-2026"},
    )
    assert bad_date_response.status_code == 400

    valid_edit_response = test_client.put(
        "/api/applications/" + str(app_id) + "/details",
        json={
            "company": "NewName",
            "role": "Backend Intern",
            "date": "2026-12-12",
            "follow_up_date": "2026-12-20",
            "job_link": "HTTPS://example.com/job",
            "notes": "Spoke with recruiter.",
        },
    )
    assert valid_edit_response.status_code == 200

    items = test_client.get("/api/applications").get_json()
    assert items[0]["company"] == "NewName"
    assert items[0]["job_link"] == "HTTPS://example.com/job"

    test_client.get("/logout")
    sign_up_user(test_client, "editorb@example.com", "secret456")
    blocked_edit = test_client.put(
        "/api/applications/" + str(app_id) + "/details",
        json={"company": "OtherUser", "role": "Intern", "date": "2026-12-12"},
    )
    assert blocked_edit.status_code == 404


# Test 14: CSV export escapes formula prefixes and only returns the logged-in user's applications
def test_csv_export_formula_safety_and_isolation(tmp_path):
    test_client = create_test_client(tmp_path)
    logged_out_csv = test_client.get("/export.csv")
    assert logged_out_csv.status_code == 302

    sign_up_user(test_client, "csva@example.com", "secret123")
    test_client.post(
        "/api/applications",
        json={
            "company": "=1+1",
            "role": "Intern",
            "date": "2026-12-17",
            "status": "Applied",
            "notes": "+SUM(A1:A2)",
        },
    )
    csv_a = test_client.get("/export.csv")
    assert csv_a.status_code == 200
    assert "text/csv" in csv_a.headers["Content-Type"]
    csv_text_a = csv_a.get_data(as_text=True)
    assert "'=1+1" in csv_text_a
    assert "'+SUM(A1:A2)" in csv_text_a

    test_client.get("/logout")
    sign_up_user(test_client, "csvb@example.com", "secret456")
    csv_b = test_client.get("/export.csv").get_data(as_text=True)
    assert "=1+1" not in csv_b


# Test 15: Skills Helper page displays the user's remaining daily AI quota before analyzing
def test_skills_helper_shows_remaining_quota(tmp_path):
    test_client = create_test_client(tmp_path)
    sign_up_user(test_client, "quota@example.com", "secret123")
    user_record = database.get_user_by_email("quota@example.com")
    today_str = datetime.now().strftime("%Y-%m-%d")
    database.increment_daily_ai_usage(user_record["id"], today_str)
    database.increment_daily_ai_usage(user_record["id"], today_str)

    page_response = test_client.get("/skills-helper")
    assert page_response.status_code == 200
    assert "Analyses left today: 8 of 10" in page_response.get_data(as_text=True)
