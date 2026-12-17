# Blissful Abodes

Responsive Flask hotel-booking project with guest OTP sign-in, a sample room catalogue, booking flow, and responsive presentation pages. Reservations submitted through Book Now are stored locally in SQLite and shown in the signed-in guest's booking history. Brevo can send booking confirmation PDFs and OTP messages.

## Run locally (Python 3.10+)

```powershell
py -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
# Edit .env and add your Brevo API key, verified sender, and notification email.
.\.venv\Scripts\python.exe -m flask --app app.py run --debug
```

Open http://127.0.0.1:5000. Room photos and Bootstrap assets are served from CDNs and need an internet connection.

## Brevo setup

1. In Brevo, create an API key and verify the sender email address.
2. Copy `.env.example` to `.env` and set a private `FLASK_SECRET_KEY`, plus `BREVO_API_KEY`, `BREVO_SENDER_EMAIL`, and `BOOKING_NOTIFICATION_EMAIL`.
3. Set `BREVO_SMS_SENDER` to a Brevo-approved sender ID if you want phone-based OTP sign-in. Email OTP works without SMS configuration.
4. Restart Flask. New bookings send the same confirmation PDF to the guest and the notification email. Guest sign-up verifies email with an OTP; sign-in can send OTP by email or SMS.

Keep `.env` private. Brevo API credentials are read server-side and never sent to the browser. The generated PDF contains booking details but excludes Aadhaar/passport numbers. The local account system is for development; use a production identity and database service before publishing the site.

## Booking history

Booking history is stored in `instance/booking_history.sqlite3` on the computer running the app. The database is created automatically when the app starts. It records guest name, age, email, address, mobile, room, dates, persons, and total. A booking is attached to the signed-in guest account. Aadhaar/passport numbers are validated for the request but are not stored.

Guests must sign in before opening the booking details step. After sign-in, the app returns to the selected room and dates.

## Main files

- `app.py`: Flask routes and sample room data.
- `config.py`: environment based Flask settings.
- `templates/`: Jinja pages and shared components.
- `static/css/style.css`: responsive hotel theme.
- `static/js/script.js`: navigation, filters, date estimates, and demo form behavior.
- `services/`: local booking storage, PDF creation, and Brevo email/SMS calls.

## Phases

1. Project structure and frontend.
2. Guest email/SMS OTP flow and local booking history.
3. Production authentication, secure sessions, CSRF, and data storage.
4. Date-aware booking and reservation locking.
5. Cloud notifications, analytics, IAM, and production deployment.

This project is for local demonstration, not production deployment. Do not commit secrets or AWS credentials. No payment processing is included.

## Deploy on Render

Set the Render service commands to:

- Build command: `pip install -r requirements.txt`
- Start command: `gunicorn app:app`

Configure the Brevo environment variables in the Render dashboard as well. Keep `gunicorn app:app` in the Render Start Command field; it is a command, not a package name.
