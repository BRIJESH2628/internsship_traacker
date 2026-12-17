import os
import sqlite3

# Default database file in the same folder as this Python file (can be changed for tests)
DEFAULT_DATABASE_PATH = os.path.join(os.path.dirname(__file__), "tracker.db")
DATABASE_PATH = os.environ.get("DATABASE_PATH") or DEFAULT_DATABASE_PATH


# Open a connection to the SQLite database file
def get_database_connection():
    active_database_path = os.environ.get("DATABASE_PATH") or DATABASE_PATH
    connection = sqlite3.connect(active_database_path)
    # Return rows that let us read columns by name
    connection.row_factory = sqlite3.Row
    return connection


# Create the users and applications tables if they do not already exist
def create_tables():
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                reminders_enabled INTEGER NOT NULL DEFAULT 1
            )
            """
        )

        # Add reminders_enabled to existing users tables without losing saved accounts
        try:
            cursor.execute(
                "ALTER TABLE users ADD COLUMN reminders_enabled INTEGER NOT NULL DEFAULT 1"
            )
        except sqlite3.OperationalError:
            pass

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                company TEXT NOT NULL,
                role TEXT NOT NULL,
                date_applied TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'Applied',
                notes TEXT NOT NULL DEFAULT '',
                job_link TEXT NOT NULL DEFAULT '',
                follow_up_date TEXT NOT NULL DEFAULT ''
            )
            """
        )

        # Add new columns to existing databases without deleting saved rows;
        # if a column already exists, SQLite raises an OperationalError which we safely ignore
        new_columns = ["notes", "job_link", "follow_up_date"]
        for column_name in new_columns:
            try:
                cursor.execute(
                    "ALTER TABLE applications ADD COLUMN " + column_name + " TEXT NOT NULL DEFAULT ''"
                )
            except sqlite3.OperationalError:
                pass

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS ai_usage (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                usage_date TEXT NOT NULL,
                request_count INTEGER NOT NULL DEFAULT 0,
                UNIQUE(user_id, usage_date)
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS password_resets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                token_hash TEXT NOT NULL UNIQUE,
                expires_at TEXT NOT NULL,
                used INTEGER NOT NULL DEFAULT 0
            )
            """
        )

        cursor.execute(
            """
            CREATE TABLE IF NOT EXISTS reminder_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                sent_date TEXT NOT NULL,
                UNIQUE(user_id, sent_date)
            )
            """
        )

        connection.commit()
    except sqlite3.Error as error:
        print("Database error while creating tables:", error)
    finally:
        if connection is not None:
            connection.close()


# Save a new user account and return its new id (or None if it fails)
def create_user(email, password_hash):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO users (email, password_hash)
            VALUES (?, ?)
            """,
            (email, password_hash),
        )
        connection.commit()
        return cursor.lastrowid
    except sqlite3.Error as error:
        print("Database error while creating user:", error)
        return None
    finally:
        if connection is not None:
            connection.close()


# Find one user by their email address, or return None if not found
def get_user_by_email(email):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id, email, password_hash, reminders_enabled
            FROM users
            WHERE email = ?
            """,
            (email,),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "email": row["email"],
            "password_hash": row["password_hash"],
            "reminders_enabled": bool(row["reminders_enabled"]),
        }
    except sqlite3.Error as error:
        print("Database error while finding user by email:", error)
        return None
    finally:
        if connection is not None:
            connection.close()


# Find one user by their id, or return None if not found
def get_user_by_id(user_id):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id, email, password_hash, reminders_enabled
            FROM users
            WHERE id = ?
            """,
            (user_id,),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "email": row["email"],
            "password_hash": row["password_hash"],
            "reminders_enabled": bool(row["reminders_enabled"]),
        }
    except sqlite3.Error as error:
        print("Database error while finding user by id:", error)
        return None
    finally:
        if connection is not None:
            connection.close()


# Add a new internship application for a specific user and return its new id
def add_application(user_id, company, role, date_applied, status="Applied", notes="", job_link="", follow_up_date=""):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO applications (user_id, company, role, date_applied, status, notes, job_link, follow_up_date)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (user_id, company, role, date_applied, status, notes, job_link, follow_up_date),
        )
        connection.commit()
        return cursor.lastrowid
    except sqlite3.Error as error:
        print("Database error while adding application:", error)
        return None
    finally:
        if connection is not None:
            connection.close()


# Get all internship applications belonging to one user as a list of dictionaries
def get_all_applications(user_id):
    connection = None
    application_list = []
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id, user_id, company, role, date_applied, status, notes, job_link, follow_up_date
            FROM applications
            WHERE user_id = ?
            ORDER BY date_applied DESC, id DESC
            """,
            (user_id,),
        )
        rows = cursor.fetchall()
        for row in rows:
            application_item = {
                "id": row["id"],
                "user_id": row["user_id"],
                "company": row["company"],
                "role": row["role"],
                "date_applied": row["date_applied"],
                "status": row["status"],
                "notes": row["notes"],
                "job_link": row["job_link"],
                "follow_up_date": row["follow_up_date"],
            }
            application_list.append(application_item)
        return application_list
    except sqlite3.Error as error:
        print("Database error while reading applications:", error)
        return []
    finally:
        if connection is not None:
            connection.close()


# Update the details of one application only if it belongs to the given user
def update_application(application_id, user_id, company, role, date_applied, notes="", job_link="", follow_up_date=""):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE applications
            SET company = ?, role = ?, date_applied = ?, notes = ?, job_link = ?, follow_up_date = ?
            WHERE id = ? AND user_id = ?
            """,
            (company, role, date_applied, notes, job_link, follow_up_date, application_id, user_id),
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error as error:
        print("Database error while updating application details:", error)
        return False
    finally:
        if connection is not None:
            connection.close()


# Update the status of one application only if it belongs to the given user
def update_application_status(application_id, user_id, new_status):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE applications
            SET status = ?
            WHERE id = ? AND user_id = ?
            """,
            (new_status, application_id, user_id),
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error as error:
        print("Database error while updating application status:", error)
        return False
    finally:
        if connection is not None:
            connection.close()


# Delete one application only if it belongs to the given user
def delete_application(application_id, user_id):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            DELETE FROM applications
            WHERE id = ? AND user_id = ?
            """,
            (application_id, user_id),
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error as error:
        print("Database error while deleting application:", error)
        return False
    finally:
        if connection is not None:
            connection.close()


# Return how many AI requests one user has made on a given date (YYYY-MM-DD)
def get_daily_ai_usage(user_id, usage_date):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT request_count
            FROM ai_usage
            WHERE user_id = ? AND usage_date = ?
            """,
            (user_id, usage_date),
        )
        row = cursor.fetchone()
        if row is None:
            return 0
        return row["request_count"]
    except sqlite3.Error as error:
        print("Database error while reading AI usage:", error)
        return 0
    finally:
        if connection is not None:
            connection.close()


# Increase the AI request counter by 1 for one user on a given date (YYYY-MM-DD)
def increment_daily_ai_usage(user_id, usage_date):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id, request_count
            FROM ai_usage
            WHERE user_id = ? AND usage_date = ?
            """,
            (user_id, usage_date),
        )
        row = cursor.fetchone()
        if row is None:
            cursor.execute(
                """
                INSERT INTO ai_usage (user_id, usage_date, request_count)
                VALUES (?, ?, 1)
                """,
                (user_id, usage_date),
            )
        else:
            cursor.execute(
                """
                UPDATE ai_usage
                SET request_count = request_count + 1
                WHERE id = ?
                """,
                (row["id"],),
            )
        connection.commit()
        return True
    except sqlite3.Error as error:
        print("Database error while updating AI usage:", error)
        return False
    finally:
        if connection is not None:
            connection.close()


# Save a hashed password reset token with an expiration timestamp
def create_password_reset_token(user_id, token_hash, expires_at):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT INTO password_resets (user_id, token_hash, expires_at, used)
            VALUES (?, ?, ?, 0)
            """,
            (user_id, token_hash, expires_at),
        )
        connection.commit()
        return cursor.lastrowid
    except sqlite3.Error as error:
        print("Database error while saving password reset token:", error)
        return None
    finally:
        if connection is not None:
            connection.close()


# Look up a password reset record by its hashed token
def get_password_reset_by_token_hash(token_hash):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id, user_id, token_hash, expires_at, used
            FROM password_resets
            WHERE token_hash = ?
            """,
            (token_hash,),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return {
            "id": row["id"],
            "user_id": row["user_id"],
            "token_hash": row["token_hash"],
            "expires_at": row["expires_at"],
            "used": bool(row["used"]),
        }
    except sqlite3.Error as error:
        print("Database error while reading password reset token:", error)
        return None
    finally:
        if connection is not None:
            connection.close()


# Mark a password reset token as used so it cannot be reused
def mark_password_reset_used(reset_id):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE password_resets
            SET used = 1
            WHERE id = ?
            """,
            (reset_id,),
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error as error:
        print("Database error while marking reset token used:", error)
        return False
    finally:
        if connection is not None:
            connection.close()


# Update one user's password hash
def update_user_password(user_id, new_password_hash):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            UPDATE users
            SET password_hash = ?
            WHERE id = ?
            """,
            (new_password_hash, user_id),
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error as error:
        print("Database error while updating password:", error)
        return False
    finally:
        if connection is not None:
            connection.close()


# Turn daily email reminders on (True) or off (False) for one user
def set_user_reminders_enabled(user_id, enabled_flag):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        stored_value = 1 if enabled_flag else 0
        cursor.execute(
            """
            UPDATE users
            SET reminders_enabled = ?
            WHERE id = ?
            """,
            (stored_value, user_id),
        )
        connection.commit()
        return cursor.rowcount > 0
    except sqlite3.Error as error:
        print("Database error while updating reminder preference:", error)
        return False
    finally:
        if connection is not None:
            connection.close()


# Find all users with reminders enabled and their overdue or due-today applications
def get_due_applications_by_user(today_date):
    connection = None
    grouped_results = {}
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT users.id AS user_id, users.email AS email,
                   applications.company AS company, applications.role AS role,
                   applications.follow_up_date AS follow_up_date, applications.status AS status
            FROM applications
            JOIN users ON applications.user_id = users.id
            WHERE users.reminders_enabled = 1
              AND applications.status IN ('Applied', 'Interview')
              AND applications.follow_up_date != ''
              AND applications.follow_up_date <= ?
            ORDER BY users.id ASC, applications.follow_up_date ASC
            """,
            (today_date,),
        )
        rows = cursor.fetchall()
        for row in rows:
            user_id = row["user_id"]
            if user_id not in grouped_results:
                grouped_results[user_id] = {
                    "user_id": user_id,
                    "email": row["email"],
                    "applications": [],
                }
            grouped_results[user_id]["applications"].append({
                "company": row["company"],
                "role": row["role"],
                "follow_up_date": row["follow_up_date"],
                "status": row["status"],
            })

        result_list = []
        for user_entry in grouped_results.values():
            result_list.append(user_entry)
        return result_list
    except sqlite3.Error as error:
        print("Database error while reading due follow-ups:", error)
        return []
    finally:
        if connection is not None:
            connection.close()


# Check if a reminder email has already been sent to this user today
def was_reminder_sent_today(user_id, sent_date):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            SELECT id
            FROM reminder_logs
            WHERE user_id = ? AND sent_date = ?
            """,
            (user_id, sent_date),
        )
        return cursor.fetchone() is not None
    except sqlite3.Error as error:
        print("Database error while checking reminder log:", error)
        return False
    finally:
        if connection is not None:
            connection.close()


# Record that a reminder email was sent to this user today
def mark_reminder_sent(user_id, sent_date):
    connection = None
    try:
        connection = get_database_connection()
        cursor = connection.cursor()
        cursor.execute(
            """
            INSERT OR IGNORE INTO reminder_logs (user_id, sent_date)
            VALUES (?, ?)
            """,
            (user_id, sent_date),
        )
        connection.commit()
        return True
    except sqlite3.Error as error:
        print("Database error while saving reminder log:", error)
        return False
    finally:
        if connection is not None:
            connection.close()
