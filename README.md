# Internship Tracker

A full-stack web app for tracking internship applications, interview stages, notes, job links, and follow-up dates in one place.

## Live Link

*(Coming soon — add your deployed URL here)*

## Screenshots

Save your 3 screenshots in the `screenshots/` folder with these filenames so they appear on GitHub:

### Login Page
![Login Page](screenshots/login.png)

### Dashboard
![Dashboard](screenshots/dashboard.png)

### Applications Table
![Applications Table](screenshots/table.png)

## Features

- **User accounts:** Sign up, log in, and log out with hashed passwords and per-user data isolation.
- **Application management:** Add, edit, and delete internship applications, or update their status (`Applied`, `Interview`, `Offer`, `Rejected`) directly in the table.
- **Pipeline & weekly chart:** See total applications sent, reply rate, stage counts, and an 8-week bar chart.
- **Job links & notes:** Attach a clickable job post URL (`http://` / `https://`) and personal notes (up to 1000 characters) to any application.
- **Follow-up reminders:** Set optional follow-up dates with automatic **Overdue** (red) and **Today** (amber) highlights and a due-count summary.
- **Search & filter:** Filter applications by company/role keyword and status.

## Tech Stack

- **Backend:** Python, Flask, SQLite (`sqlite3`)
- **Frontend:** HTML, CSS, JavaScript (`fetch`)

## How to Run It on Your Computer

1. Clone or download this repository and open the project folder:
   ```bash
   cd internship_tracker
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   ```
   - On Windows (Command Prompt / PowerShell):
     ```bash
     venv\Scripts\activate
     ```
   - On macOS / Linux:
     ```bash
     source venv/bin/activate
     ```
3. Install the required packages:
   ```bash
   pip install -r requirements.txt
   ```
4. (Optional locally, required before deploying) Set a secret key environment variable:
   ```bash
   set SECRET_KEY=replace-with-a-long-random-string
   ```
5. Start the Flask server:
   ```bash
   python app.py
   ```
6. Open `http://127.0.0.1:5000` in your browser, create an account, and start adding applications.

## How It Works

1. `app.py` runs the Flask web server, handles `/signup`, `/login`, `/logout`, and serves the `/api/applications` JSON endpoints.
2. `templates/` holds the HTML pages (`index.html`, `login.html`, `signup.html`) rendered by Flask.
3. `static/` holds `style.css` for the layout and `script.js` for calling the API with `fetch` and updating the page.
4. `database.py` manages the SQLite database (`tracker.db`), which stores accounts in the `users` table (`id`, `email`, `password_hash`).
5. Every application is saved in the `applications` table (`id`, `user_id`, `company`, `role`, `date_applied`, `status`, `notes`, `job_link`, `follow_up_date`) linked to its owner's `user_id`.

## How to Run the Tests

1. Check Python syntax for both backend files:
   ```bash
   python -m py_compile app.py database.py
   ```
2. Start the server with `python app.py` and open `http://127.0.0.1:5000`:
   - Confirm logged-out visits to `/` redirect to `/login` and `/api/applications` returns a `401` JSON error.
   - Create two accounts, add/edit/delete applications in each, and confirm neither account can see or edit the other's data.

## Future Ideas

- Export applications to a CSV file
- Sort table columns by date, company, or follow-up date
- Add a dark mode toggle
- Send email reminders for upcoming follow-ups

## What I Learned

*(Write 3–4 sentences here in your own words about what you learned building this project — interviewers often start from this section!)*
