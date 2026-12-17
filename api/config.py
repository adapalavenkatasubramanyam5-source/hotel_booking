import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    SECRET_KEY=os.environ.get('FLASK_SECRET_KEY','local-development-key-change-me')
    SESSION_COOKIE_HTTPONLY=True
    SESSION_COOKIE_SAMESITE='Lax'
    SESSION_COOKIE_SECURE=os.environ.get('FLASK_ENV')=='production'
    BREVO_API_KEY=os.environ.get('BREVO_API_KEY','')
    BREVO_SENDER_EMAIL=os.environ.get('BREVO_SENDER_EMAIL','')
    BREVO_SENDER_NAME=os.environ.get('BREVO_SENDER_NAME','Blissful Abodes')
    BREVO_SMS_SENDER=os.environ.get('BREVO_SMS_SENDER','')
    BOOKING_NOTIFICATION_EMAIL=os.environ.get('BOOKING_NOTIFICATION_EMAIL','')
    OTP_TTL_SECONDS=600
