"""Brevo transactional email and SMS delivery helpers."""

import base64
from html import escape
import json
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


class BrevoError(RuntimeError):
    """Raised when Brevo is not configured or rejects a delivery request."""


def _brevo_post(endpoint, payload):
    api_key = os.environ.get('BREVO_API_KEY', '').strip()
    if not api_key:
        raise BrevoError('BREVO_API_KEY is not configured.')
    request = Request(
        f'https://api.brevo.com/v3/{endpoint}',
        data=json.dumps(payload).encode('utf-8'),
        headers={
            'api-key': api_key,
            'accept': 'application/json',
            'content-type': 'application/json',
        },
        method='POST',
    )
    try:
        with urlopen(request, timeout=20) as response:
            return json.loads(response.read().decode('utf-8') or '{}')
    except HTTPError as exc:
        detail = exc.read().decode('utf-8', errors='replace')[:500]
        raise BrevoError(f'Brevo returned HTTP {exc.code}: {detail}') from exc
    except (URLError, TimeoutError) as exc:
        raise BrevoError('Could not connect to Brevo. Check network access and try again.') from exc


def _sender():
    email = os.environ.get('BREVO_SENDER_EMAIL', '').strip()
    if not email:
        raise BrevoError('BREVO_SENDER_EMAIL is not configured.')
    return {
        'email': email,
        'name': os.environ.get('BREVO_SENDER_NAME', 'Blissful Abodes').strip() or 'Blissful Abodes',
    }


def send_email(to_email, subject, html_content, *, text_content=None, attachment=None, attachment_name=None):
    payload = {
        'sender': _sender(),
        'to': [{'email': to_email}],
        'subject': subject,
        'htmlContent': html_content,
    }
    if text_content:
        payload['textContent'] = text_content
    if attachment is not None:
        payload['attachment'] = [{
            'name': attachment_name or 'booking-confirmation.pdf',
            'content': base64.b64encode(attachment).decode('ascii'),
        }]
    return _brevo_post('smtp/email', payload)


def send_sms(phone_number, content):
    sender = os.environ.get('BREVO_SMS_SENDER', '').strip()
    if not sender:
        raise BrevoError('BREVO_SMS_SENDER is not configured for phone OTP.')
    recipient = ''.join(character for character in phone_number if character.isdigit())
    if len(recipient) == 10:
        recipient = '91' + recipient
    return _brevo_post('transactionalSMS/send', {
        'sender': sender,
        'recipient': recipient,
        'content': content,
        'type': 'transactional',
    })


def send_booking_pdfs(booking, pdf_bytes):
    owner_email = os.environ.get('BOOKING_NOTIFICATION_EMAIL', '').strip()
    if not owner_email:
        raise BrevoError('BOOKING_NOTIFICATION_EMAIL is not configured.')
    customer_email = booking['guest_email'].strip()
    filename = f"Booking-{booking['reference']}.pdf"
    subject = f"Booking confirmation {booking['reference']} - Blissful Abodes"
    guest_name = escape(booking['guest_name'])
    room_name = escape(booking['room_name'])
    guest_address = escape(booking['guest_address'])
    mobile = escape(booking['mobile'])
    html_content = (
        f'<p>Dear {guest_name},</p>'
        f'<p>Your reservation for {room_name} has been saved.</p>'
        f'<p>Reference: <strong>{booking["reference"]}</strong><br>'
        f'Stay: {booking["check_in"]} to {booking["check_out"]}<br>'
        f'Persons: {booking["guests"]}<br>Total: INR {booking["total"]:,.0f}</p>'
        '<p>Your booking confirmation PDF is attached.</p>'
    )
    send_email(customer_email, subject, html_content, attachment=pdf_bytes, attachment_name=filename)
    if owner_email.casefold() != customer_email.casefold():
        owner_content = (
            f'<p>A new booking has been saved.</p><p>Reference: <strong>{booking["reference"]}</strong><br>'
            f'Guest: {guest_name}<br>Email: {escape(customer_email)}<br>Phone: {mobile}<br>'
            f'Address: {guest_address}<br>Room: {room_name}<br>'
            f'Stay: {booking["check_in"]} to {booking["check_out"]}<br>'
            f'Persons: {booking["guests"]}<br>Total: INR {booking["total"]:,.0f}</p>'
            '<p>The booking confirmation PDF is attached.</p>'
        )
        send_email(owner_email, f"New booking {booking['reference']} - Blissful Abodes", owner_content,
                   attachment=pdf_bytes, attachment_name=filename)
