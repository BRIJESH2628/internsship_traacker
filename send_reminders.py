from datetime import datetime
import database
import email_helper

# Load .env settings when running this script directly from the terminal or a scheduler
email_helper.load_env_file()


# Build the plain-text email body listing one user's overdue and today follow-ups
def build_reminder_email_body(application_list, today_date):
    lines = [
        "Hi!",
        "",
        "Here are your internship follow-ups due on or before " + today_date + ":",
        "",
    ]
    for application_item in application_list:
        label = "Today" if application_item["follow_up_date"] == today_date else "Overdue"
        lines.append(
            "- "
            + application_item["company"]
            + " ("
            + application_item["role"]
            + ") — Follow up: "
            + application_item["follow_up_date"]
            + " ["
            + label
            + "]"
        )
    lines.append("")
    lines.append("Open your Internship Tracker to update them.")
    return "\n".join(lines)


# Check all users for due follow-ups and send at most one reminder email per user per day
def send_daily_reminders():
    database.create_tables()
    today_date = datetime.now().strftime("%Y-%m-%d")
    users_with_due = database.get_due_applications_by_user(today_date)

    sent_count = 0
    for user_entry in users_with_due:
        user_id = user_entry["user_id"]
        if database.was_reminder_sent_today(user_id, today_date):
            continue

        subject = "Internship Tracker: Follow-ups due (" + str(len(user_entry["applications"])) + ")"
        body_text = build_reminder_email_body(user_entry["applications"], today_date)
        was_sent, status_message = email_helper.send_email(user_entry["email"], subject, body_text)
        if was_sent:
            database.mark_reminder_sent(user_id, today_date)
            sent_count = sent_count + 1
        else:
            print("Reminder not emailed to", user_entry["email"] + ":", status_message)

    return sent_count


# Run the daily reminder job when executed directly
if __name__ == "__main__":
    total_sent = send_daily_reminders()
    print("Finished reminder check. Emails sent:", total_sent)
