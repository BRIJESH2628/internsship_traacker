import os
import sqlite3

# Store the database file in the same folder as this Python file
DATABASE_PATH = os.path.join(os.path.dirname(__file__), "tracker.db")


# Open a connection to the SQLite database file
def get_database_connection():
    connection = sqlite3.connect(DATABASE_PATH)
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
                password_hash TEXT NOT NULL
            )
            """
        )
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
            SELECT id, email, password_hash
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
            SELECT id, email, password_hash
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
