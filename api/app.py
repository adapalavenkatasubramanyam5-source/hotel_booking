from datetime import date
import hashlib
import hmac
import re
import secrets
import time
from uuid import uuid4

from flask import Flask, abort, redirect, render_template, request, session, url_for
from config import Config
from services.booking import create_booking_pdf
from services.database import (
    check_otp, create_booking, create_user, delete_otp, get_bookings, get_otp,
    get_user_by_email, get_user_by_mobile_key, init_db, save_otp,
)
from services.notification import BrevoError, send_booking_pdfs, send_email, send_sms
from urllib.parse import quote

app = Flask(__name__)
app.config.from_object(Config)
app.config["PROPERTY"] = {"phone": "+91 832 555 0142", "email": "hello@blissfulabodes.example", "address": "18 Palm Cove Road, Goa, India", "pin": "403001"}
init_db()

ROOM_TEMPLATES = [
    {"type":"Suite","size":"48 m²","capacity":5,"image":"https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1200&q=85","images":["https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1200&q=85","https://images.unsplash.com/photo-1617104678098-de229db51175?auto=format&fit=crop&w=1200&q=85","https://images.unsplash.com/photo-1600607687939-ce8a6c25118c?auto=format&fit=crop&w=1200&q=85"],"description":"A light-filled coastal retreat with thoughtful details.","facilities":["Ocean view","Private balcony","Rain shower","High-speed Wi-Fi"]},
    {"type":"Deluxe","size":"36 m²","capacity":4,"image":"https://images.unsplash.com/photo-1617104678098-de229db51175?auto=format&fit=crop&w=1200&q=85","images":["https://images.unsplash.com/photo-1617104678098-de229db51175?auto=format&fit=crop&w=1200&q=85","https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1200&q=85","https://images.unsplash.com/photo-1600210492486-724fe5c67fb0?auto=format&fit=crop&w=1200&q=85"],"description":"A calm garden hideaway for slow mornings and restorative evenings.","facilities":["Garden terrace","Queen bed","Rain shower","Breakfast included"]},
    {"type":"Classic","size":"30 m²","capacity":3,"image":"https://images.unsplash.com/photo-1618221195710-dd6b41faaea6?auto=format&fit=crop&w=1200&q=85","images":["https://images.unsplash.com/photo-1618221195710-dd6b41faaea6?auto=format&fit=crop&w=1200&q=85","https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1200&q=85","https://images.unsplash.com/photo-1617104678098-de229db51175?auto=format&fit=crop&w=1200&q=85"],"description":"Natural textures and a restful king bed make an inviting island base.","facilities":["King bed","Work desk","Rain shower","Garden view"]},
]

def commons_photo(filename):
    encoded_filename = quote(filename, safe='')
    file_page = quote(filename.replace(' ', '_'), safe=':')
    return {
        "src": f"https://commons.wikimedia.org/wiki/Special:FilePath/{encoded_filename}?width=1200",
        "credit_url": f"https://commons.wikimedia.org/wiki/File:{file_page}",
    }


def booking_owner_key(identity):
    value = (identity or "").strip()
    if "@" in value:
        return "email:" + value.casefold()
    digits = re.sub(r"\D", "", value)
    if digits.startswith("91") and len(digits) == 12:
        digits = digits[2:]
    return "phone:" + digits if digits else "identity:" + value.casefold()


def safe_local_redirect(target):
    return target if target and target.startswith('/') and not target.startswith('//') and '\\' not in target else None


def phone_key(value):
    digits = re.sub(r'\D', '', value or '')
    if digits.startswith('0091') and len(digits) == 14:
        digits = digits[4:]
    elif digits.startswith('91') and len(digits) == 12:
        digits = digits[2:]
    return digits


def otp_digest(identity, purpose, code):
    secret = app.config['SECRET_KEY'].encode('utf-8')
    message = f'{identity}:{purpose}:{code}'.encode('utf-8')
    return hmac.new(secret, message, hashlib.sha256).hexdigest()


def issue_otp(identity, purpose, channel, *, email='', full_name='', mobile=''):
    code = f'{secrets.randbelow(1_000_000):06d}'
    now = int(time.time())
    if not save_otp(identity, purpose, otp_digest(identity, purpose, code),
                    now + app.config['OTP_TTL_SECONDS'], now,
                    full_name=full_name, email=email, mobile=mobile):
        raise BrevoError('Please wait one minute before requesting another code.')
    try:
        if channel == 'email':
            send_email(
                email,
                'Your Blissful Abodes verification code',
                f'<p>Your verification code is <strong>{code}</strong>.</p><p>It expires in 10 minutes. If you did not request it, ignore this email.</p>',
                text_content=f'Your Blissful Abodes verification code is {code}. It expires in 10 minutes.',
            )
        else:
            send_sms(mobile, f'Blissful Abodes code: {code}. Expires in 10 minutes.')
    except BrevoError:
        delete_otp(identity, purpose)
        raise

GOA_PLACE_DATA = [
    {
        "name": "Miramar Beach",
        "description": "A broad stretch of sand by Panaji, especially lovely for a coastal walk at sunset.",
        "photos": ["Miramar 24022016.jpg", "Miramar Beach 012016.jpg", "Miramar Beach 2.JPG", "Miramar beach goa.JPG", "Miramar Beach, Panji, Goa - panoramio.jpg"],
    },
    {
        "name": "Dona Paula",
        "description": "A seaside viewpoint and bay with sweeping views over the water.",
        "photos": ["Dona Paula (16875316054).jpg", "Dona Paula (17310281380).jpg", "Dona Paula (17497870795).jpg", "Dona Paula - panoramio (2).jpg", "Dona Paula Jetty.jpg"],
    },
    {
        "name": "Fontainhas",
        "description": "Panaji’s heritage quarter, known for colorful Portuguese-era homes and narrow lanes.",
        "photos": ["A house on the streets of Fontainhas, Panaji (02).jpg", "A house on the streets of Fontainhas, Panaji (05).jpg", "A house on the streets of Fontainhas, Panaji (07).jpg", "A Guest house on the streets of Fontainhas, Panaji.jpg", "Pathway in Fontainhas with potted plants and Transformers.jpg"],
    },
    {
        "name": "Reis Magos Fort",
        "description": "A historic riverside fort across the Mandovi from Panaji, with views over the water.",
        "photos": ["Reis Magos Fort Bardez Goa 01.jpg", "Reis Magos Fort,Goa.jpg", "Reis Magos Fort Goa vrvbgoa2k24 (10).jpg", "Reis Magos Fort Goa vrvbgoa2k24 (107).jpg", "Reis Magos Fort Goa vrvbgoa2k24 (145).jpg"],
    },
    {
        "name": "Basilica of Bom Jesus",
        "description": "Explore the baroque church and heritage precinct in Old Goa, a UNESCO World Heritage site.",
        "photos": ["Basilica de Bom Jesus.jpg", "Basilica of Bom Jesus 01.jpg", "Basilica of Bom Jesus 02.jpg", "Basilica of Bom Jesus AG001.jpg", "Basilica Of Bom Jesus 3.jpg"],
    },
    {
        "name": "Our Lady of the Immaculate Conception Church",
        "description": "Visit Panaji’s landmark church, known for its bright white façade and sweeping steps.",
        "photos": ["Church of Immaculate Conception, Panjim 1.jpg", "Church of Immaculate Conception, Panjim 2.jpg", "Church of Immaculate Conception, Panjim 4.jpg", "Our Lady of the Immaculate Conception Church Goa.jpg", "Our Lady of the Immaculate Conception Church in Night.jpg"],
    },
    {
        "name": "Goa Science Centre",
        "description": "A family-friendly science museum and planetarium in the Miramar area.",
        "photos": ["Entrance to Goa Science Center.jpg", "Goa Science Centre at Miramar 2.jpg", "Goa Science Centre at Miramar 3.jpg", "Goa Science Centre at Miramar, circa 2006.jpg", "Pipeline for sound tricks at the Goa Science Museum, Miramar. Circa 2006.jpg"],
    },
    {
        "name": "Salim Ali Bird Sanctuary",
        "description": "Explore a quiet mangrove sanctuary on Chorao Island along the Mandovi River.",
        "photos": ["Dr Salim Ali Bird Sanctuary.jpg", "Early morning in Sanctuary.jpg", "Morning Panorma.jpg", "Salim Ali Bird Sanctuary, Goa.jpg", "Salim ali sanctuary walkway.jpg"],
    },
    {
        "name": "Se Cathedral",
        "description": "See one of the great historic churches in Old Goa, with a richly detailed interior.",
        "photos": ["0471 Old Goa - Sé Cathedral 2006-02-13 17-36-03 (10543535834).jpg", "0476 Old Goa 2006-02-13 17-45-36 (10543531126).jpg", "Bell Tower on Se Cathedral.jpg", "Monument at Old Goa -- Se Cathedral 02.jpg", "Se Cathedral 1, Old Goa.jpg"],
    },
    {
        "name": "Fort Aguada",
        "description": "Walk the historic ramparts and take in wide coastal views at this seventeenth-century fort.",
        "photos": ["Aguada fort Goa vrvbgoa2k24 (1).jpg", "Aguada fort Goa vrvbgoa2k24 (10).jpg", "Fort Aguada - the seventeenth-century Portuguese fort, in Goa.jpg", "Fort Aguada Remote view 25012016.jpg", "View of Arabian Sea from Fort Aguada (2005).jpg"],
    },
]
GOA_PLACES = [
    {
        **place,
        "images": [commons_photo(photo) for photo in place["photos"]],
        "maps_url": f"https://www.google.com/maps/search/?api=1&query={quote(place['name'] + ', Goa')}",
    }
    for place in GOA_PLACE_DATA
]
PHOTO_SETS = [
    ["photo-1600607687939-ce8a6c25118c", "photo-1611892440504-42a792e24d32", "photo-1617104678098-de229db51175"],
    ["photo-1617104678098-de229db51175", "photo-1600210492486-724fe5c67fb0", "photo-1618221195710-dd6b41faaea6"],
    ["photo-1618221195710-dd6b41faaea6", "photo-1600607687939-ce8a6c25118c", "photo-1600210492486-724fe5c67fb0"],
]
for index, room_template in enumerate(ROOM_TEMPLATES):
    room_template["images"] = [f"https://images.unsplash.com/{photo}?auto=format&fit=crop&w=1500&q=90" for photo in PHOTO_SETS[index]]
    room_template["image"] = room_template["images"][0]
ROOM_IMAGE_POOLS = {'room': ['photo-1600210492486-724fe5c67fb0', 'photo-1617104678098-de229db51175', 'photo-1618221195710-dd6b41faaea6', 'photo-1600607687939-ce8a6c25118c', 'photo-1611892440504-42a792e24d32', 'photo-1616486338812-3dadae4b4ace'], 'bedroom': ['photo-1611892440504-42a792e24d32', 'photo-1600607687939-ce8a6c25118c', 'photo-1617104678098-de229db51175', 'photo-1618221195710-dd6b41faaea6', 'photo-1540518614846-7eded433c457', 'photo-1615874694520-474822394e73'], 'furniture': ['photo-1616486338812-3dadae4b4ace', 'photo-1600566753086-00f18fb6b3ea', 'photo-1600210492486-724fe5c67fb0', 'photo-1556912167-f556f1f39fdf', 'photo-1618221195710-dd6b41faaea6', 'photo-1617104678098-de229db51175']}
ROOMS = []
FURNITURE = {"102", "202", "302", "402", "502", "602", "103", "203", "303", "403", "503", "603"}
DOUBLE_ROOMS = {f"{floor}01" for floor in range(1, 7)}
CLASSIC = DOUBLE_ROOMS | {f"{floor}04" for floor in range(1, 7)}
VIEW_POINT = {f"{floor}02" for floor in range(2, 7)}
for floor in range(1, 7):
    for slot in range(1, 6):
        template = ROOM_TEMPLATES[(slot - 1) % len(ROOM_TEMPLATES)]
        premium = slot <= 2
        room_number = f"{floor}{slot:02d}"
        base_price = (12500 if slot == 1 else 10500) if premium else (8500 if slot == 3 else 6500)
        price = base_price + (floor - 1) * 500
        original = round(price * 1.15 / 500) * 500
        room = dict(template)
        room.update({"id":f"room-{room_number}","name":f"Floor {floor} {template['type']} Room {room_number}","price":price,"original_price":original,"capacity":template["capacity"],"floor":floor,"room_number":room_number,"ac":"AC" if slot % 2 else "Non-AC","tag":f"Save {round((original-price)*100/original)}% · {'Premium' if premium else 'Great value'}"})
        room_index = (floor - 1) * 5 + (slot - 1)
        room_photo_ids = [ROOM_IMAGE_POOLS[category][room_index % len(ROOM_IMAGE_POOLS[category])] for category in ("room", "bedroom", "furniture")]
        room["images"] = [f"https://images.unsplash.com/{photo}?auto=format&fit=crop&w=1500&q=90" for photo in room_photo_ids]
        room["image"] = room["images"][0]
        if room_number == "101":
            room["images"] = ["/static/images/room-101-bedroom.jpg", "/static/images/room-101-view.jpg", "/static/images/room-101-bathroom.jpg"]
            room["image"] = room["images"][0]
            room["gallery_labels"] = ["Bedroom", "Outdoor view", "Bathroom"]
        if room_number in {"105", "205", "305", "405", "505", "605"}:
            room["images"] = ["/static/images/suite-courtyard.jpg", "/static/images/suite-bathroom.jpg", "/static/images/suite-bedroom.jpg"]
            room["image"] = room["images"][0]
            room["gallery_labels"] = ["Courtyard view", "Bathroom", "Bedroom"]
        if room_number in {"101", "201", "301", "401", "501", "601"}:
            room["images"] = ["/static/images/suite-101-bathroom.jpg", "/static/images/suite-101-bedroom.jpg", "/static/images/suite-101-courtyard.jpg"]
            room["image"] = room["images"][0]
            room["gallery_labels"] = ["Bathroom", "Bedroom", "Courtyard"]
        if room_number in {"102", "202", "302", "402", "502", "602"}:
            room["images"] = ["/static/images/suite-102-lounge.jpg", "/static/images/suite-102-bedroom.jpg", "/static/images/suite-102-bathroom.jpg"]
            room["image"] = room["images"][0]
            room["gallery_labels"] = ["Lounge", "Bedroom", "Bathroom"]
        if room_number in {"104", "204", "304", "404", "504", "604"}:
            room["images"] = ["/static/images/suite-104-view.jpg", "/static/images/suite-104-bathroom.jpg", "/static/images/suite-104-bedroom.jpg"]
            room["image"] = room["images"][0]
            room["gallery_labels"] = ["Room view", "Bathroom", "Bedroom"]
        room_type_ids = ["type1"]
        if room_number in FURNITURE:
            room_type_ids.append("type2")
        if room_number in CLASSIC:
            room_type_ids.append("type3")
        if room_number in VIEW_POINT:
            room_type_ids.append("type4")
        if room_number in DOUBLE_ROOMS:
            room_type_ids.append("type5")
        room["room_types"] = room_type_ids
        category_names = {"type2": "Furniture", "type3": "Classic", "type4": "View point", "type5": "Double rooms"}
        room["category_label"] = " · ".join(category_names[item] for item in room_type_ids if item != "type1")
        room["name"] = f"Floor {floor} Room {room_number}"
        if room_number == "104":
            room["images"] = ["/static/images/room-104-bedroom.jpg", "/static/images/room-104-bathroom.jpg", "/static/images/room-104-lounge.jpg"]
            room["image"] = room["images"][0]
            room["gallery_labels"] = ["Bedroom", "Bathroom", "Lounge"]
        ROOMS.append(room)

@app.route('/')
def index():
    rooms_by_number = {room['room_number']: room for room in ROOMS}
    featured_room_types = [
        ('Type 1 — All type rooms', '601'),
        ('Type 2 — Furniture rooms', '102'),
        ('Type 3 — Classic rooms', '104'),
        ('Type 4 — View point rooms', '202'),
        ('Type 5 — Double rooms', '101'),
    ]
    featured_rooms = []
    for room_type, room_number in featured_room_types:
        room = dict(rooms_by_number[room_number])
        room['showcase_type'] = room_type
        featured_rooms.append(room)
    return render_template('index.html', rooms=featured_rooms, places=GOA_PLACES)
@app.route('/settings')
def settings(): return render_template('settings.html')
@app.route('/logout', methods=['GET','POST'])
def logout():
    session.pop('user_signed_in', None)
    session.pop('user_identity', None)
    session.pop('user_role', None)
    return render_template('login.html', logged_out=True)
@app.route('/rooms')
def rooms(): return render_template('rooms.html', rooms=ROOMS)
@app.route('/rooms/<room_id>')
def room_detail(room_id):
    room=next((x for x in ROOMS if x['id']==room_id),None)
    if not room: abort(404)
    return render_template('room_details.html',room=room,today=date.today().isoformat())
@app.route('/about')
def about(): return render_template('about.html')
@app.route('/contact')
def contact(): return render_template('contact.html')
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        identity = request.form.get('identity', '').strip()
        next_url = safe_local_redirect(request.form.get('next', ''))
        if '@' in identity and re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', identity):
            user = get_user_by_email(identity)
            channel = 'email'
            otp_identity = 'email:' + identity.casefold()
            destination = user['email'] if user else identity
        else:
            key = phone_key(identity)
            user = get_user_by_mobile_key(key) if 10 <= len(key) <= 15 else None
            channel = 'sms'
            otp_identity = 'phone:' + key
            destination = user['mobile'] if user else identity
        if not user:
            return render_template('login.html', login_error='No guest account was found for that email or mobile number. Please sign up first.', identity=identity, next_url=next_url or request.form.get('next', ''))
        try:
            issue_otp(otp_identity, 'login', channel, email=user['email'], mobile=destination)
        except BrevoError as exc:
            app.logger.warning('Login OTP delivery could not be started: %s', exc)
            return render_template('login.html', login_error='Could not send your verification code. Check the Brevo settings and try again.', identity=identity, next_url=next_url or request.form.get('next', ''))
        session['otp_pending_identity'] = otp_identity
        session['otp_pending_purpose'] = 'login'
        session['otp_pending_channel'] = channel
        session['otp_pending_destination'] = destination
        session['otp_pending_next'] = next_url or ''
        return redirect(url_for('verify_otp'))
    return render_template('login.html', next_url=safe_local_redirect(request.args.get('next', '')) or '')


@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('register.html', next_url=safe_local_redirect(request.args.get('next', '')) or '')
    full_name = request.form.get('full_name', '').strip()
    email = request.form.get('email', '').strip().casefold()
    mobile = request.form.get('mobile', '').strip()
    next_url = safe_local_redirect(request.form.get('next', '')) or ''
    key = phone_key(mobile)
    if not full_name or len(full_name) > 120 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email) or not 10 <= len(key) <= 15:
        return render_template('register.html', error='Enter a name, valid email address, and mobile number with 10–15 digits.', full_name=full_name, email=email, mobile=mobile, next_url=next_url), 400
    if get_user_by_email(email) or get_user_by_mobile_key(key):
        return render_template('register.html', error='An account already uses that email or mobile number. Please sign in.', full_name=full_name, email=email, mobile=mobile, next_url=next_url), 409
    otp_identity = 'email:' + email
    try:
        issue_otp(otp_identity, 'register', 'email', email=email, full_name=full_name, mobile=mobile)
    except BrevoError as exc:
        app.logger.warning('Registration OTP delivery could not be started: %s', exc)
        return render_template('register.html', error='Could not send your verification code. Check the Brevo settings and try again.', full_name=full_name, email=email, mobile=mobile, next_url=next_url), 503
    session['otp_pending_identity'] = otp_identity
    session['otp_pending_purpose'] = 'register'
    session['otp_pending_channel'] = 'email'
    session['otp_pending_destination'] = email
    session['otp_pending_next'] = next_url
    return redirect(url_for('verify_otp'))


@app.route('/verify-otp', methods=['GET', 'POST'])
def verify_otp():
    identity = session.get('otp_pending_identity')
    purpose = session.get('otp_pending_purpose')
    if not identity or purpose not in {'login', 'register'}:
        return redirect(url_for('login'))
    error = None
    if request.method == 'POST':
        code = request.form.get('otp', '').strip()
        if not re.fullmatch(r'\d{6}', code):
            error = 'Enter the six-digit verification code.'
        else:
            record = check_otp(identity, purpose, otp_digest(identity, purpose, code), int(time.time()))
            if not record:
                error = 'That code is invalid or expired. Request a new code and try again.'
            else:
                if purpose == 'register':
                    created = create_user(record['email'], record['full_name'], record['mobile'], phone_key(record['mobile']))
                    if not created:
                        session.pop('otp_pending_identity', None)
                        session.pop('otp_pending_purpose', None)
                        return render_template('register.html', error='That email or mobile number is already registered. Please sign in.', next_url=session.get('otp_pending_next', '')), 409
                    user = get_user_by_email(record['email'])
                else:
                    user = get_user_by_email(record['email'])
                if not user:
                    error = 'The guest account could not be found. Please sign in again.'
                else:
                    session['user_signed_in'] = True
                    session['user_role'] = 'guest'
                    session['user_identity'] = user['email']
                    session['user_full_name'] = user['full_name']
                    next_url = safe_local_redirect(session.get('otp_pending_next', ''))
                    for key_name in ('otp_pending_identity', 'otp_pending_purpose', 'otp_pending_channel', 'otp_pending_destination', 'otp_pending_next'):
                        session.pop(key_name, None)
                    return redirect(next_url or url_for('profile'))
    return render_template(
        'verify_otp.html',
        error=error,
        destination=session.get('otp_pending_destination', ''),
        channel=session.get('otp_pending_channel', 'email'),
    )


@app.route('/resend-otp', methods=['POST'])
def resend_otp():
    identity = session.get('otp_pending_identity')
    purpose = session.get('otp_pending_purpose')
    channel = session.get('otp_pending_channel')
    record = get_otp(identity, purpose) if identity and purpose else None
    if not record:
        return redirect(url_for('login'))
    try:
        issue_otp(identity, purpose, channel, email=record['email'], full_name=record['full_name'], mobile=record['mobile'])
        message = 'A new verification code was sent.'
    except BrevoError as exc:
        message = 'Could not resend the code. Wait one minute and check your Brevo settings.'
        app.logger.info('OTP resend unavailable: %s', exc)
    return render_template('verify_otp.html', message=message, destination=session.get('otp_pending_destination', ''), channel=channel)
@app.route('/booking/<room_id>', methods=['GET','POST'])
def booking(room_id):
    room=next((x for x in ROOMS if x['id']==room_id),None)
    if not room: abort(404)
    if not session.get('user_signed_in') or session.get('user_role') != 'guest':
        return redirect(url_for('login', next=request.full_path))
    if request.method == 'GET':
        stay = {
            'check_in': request.args.get('check_in', ''),
            'check_out': request.args.get('check_out', ''),
            'guests': request.args.get('guests', '2'),
        }
        try:
            check_in = date.fromisoformat(stay['check_in'])
            check_out = date.fromisoformat(stay['check_out'])
            guests = int(stay['guests'])
        except (ValueError, TypeError):
            return redirect(url_for('room_detail', room_id=room_id))
        if check_in < date.today() or check_out <= check_in or not 2 <= guests <= room['capacity']:
            return redirect(url_for('room_detail', room_id=room_id))
        nights = (check_out - check_in).days
        stay['nights'] = nights
        stay['total'] = nights * room['price']
        return render_template('booking.html', room=room, stay=stay, guest={})

    stay = {
        'check_in': request.form.get('check_in', ''),
        'check_out': request.form.get('check_out', ''),
        'guests': request.form.get('guests', '2'),
    }
    guest = {
        'full_name': request.form.get('full_name', '').strip(),
        'age': request.form.get('age', '').strip(),
        'email': request.form.get('email', '').strip(),
        'address': request.form.get('address', '').strip(),
        'mobile': request.form.get('mobile', '').strip(),
        'id_type': request.form.get('id_type', ''),
        'id_number': request.form.get('id_number', '').strip(),
    }
    try:
        check_in = date.fromisoformat(stay['check_in'])
        check_out = date.fromisoformat(stay['check_out'])
        age = int(guest['age'])
        guests = int(stay['guests'])
    except (ValueError, TypeError):
        stay['nights'] = 0
        stay['total'] = 0
        return render_template('booking.html', room=room, stay=stay, guest=guest, error='Enter valid stay dates, guest age, and guest count.'), 400

    stay['nights'] = max((check_out - check_in).days, 0)
    stay['total'] = stay['nights'] * room['price']

    mobile_digits = re.sub(r'\D', '', guest['mobile'])
    valid_id = (guest['id_type'] == 'aadhaar' and re.fullmatch(r'\d{12}', guest['id_number'])) or (
        guest['id_type'] == 'passport' and re.fullmatch(r'[A-Za-z0-9]{6,20}', guest['id_number'])
    )
    if check_in < date.today() or check_out <= check_in:
        error = 'Choose a future check-in date and a check-out date after check-in.'
    elif not 2 <= guests <= room['capacity']:
        error = f"Choose between 2 and {room['capacity']} guests for this room."
    elif not guest['full_name'] or not 18 <= age <= 120:
        error = 'Enter the lead guest’s name and an age of at least 18.'
    elif not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', guest['email']):
        error = 'Enter a valid email address.'
    elif not guest['address']:
        error = 'Enter the guest’s address.'
    elif not 10 <= len(mobile_digits) <= 15:
        error = 'Enter a mobile number with 10–15 digits.'
    elif not valid_id:
        error = 'Enter a valid 12-digit Aadhaar number or 6–20 character passport number.'
    else:
        error = None
    if error:
        return render_template('booking.html', room=room, stay=stay, guest=guest, error=error), 400

    nights = stay['nights']
    identity = session.get('user_identity') if session.get('user_role') == 'guest' else None
    owner_key = booking_owner_key(identity or guest['mobile'])
    reference = 'BA-' + uuid4().hex[:8].upper()
    booking_record = {
        'reference': reference,
        'owner_key': owner_key,
        'room_id': room['id'],
        'room_name': room['name'],
        'guest_name': guest['full_name'],
        'guest_age': age,
        'guest_email': guest['email'],
        'guest_address': guest['address'],
        'mobile': guest['mobile'],
        'check_in': check_in.isoformat(),
        'check_out': check_out.isoformat(),
        'guests': guests,
        'nights': nights,
        'total': nights * room['price'],
    }
    create_booking(booking_record)
    try:
        pdf_bytes = create_booking_pdf(booking_record)
        send_booking_pdfs(booking_record, pdf_bytes)
        email_status = 'Confirmation PDF sent to the guest and the configured property email.'
    except Exception as exc:
        app.logger.warning('Booking %s was saved, but Brevo email delivery failed: %s', reference, exc)
        email_status = 'Booking saved, but both confirmation emails could not be confirmed. Check the Brevo configuration.'
    return render_template('booking.html', room=room, booking_saved={
        'reference': reference,
        'check_in': check_in.isoformat(),
        'check_out': check_out.isoformat(),
        'guests': guests,
        'nights': nights,
        'total': nights * room['price'],
        'guest_name': guest['full_name'],
        'email_status': email_status,
    })
@app.route('/dashboard')
def guest_dashboard():
    if not session.get('user_signed_in') or session.get('user_role') != 'guest':
        return redirect(url_for('login'))
    bookings = get_bookings(booking_owner_key(session.get('user_identity')))
    nights_booked = sum(item['nights'] for item in bookings)
    upcoming = sum(item['check_in'] >= date.today().isoformat() for item in bookings)
    guest_since = min((item['created_at'][:4] for item in bookings), default='—')
    return render_template('guest_dashboard.html', bookings=bookings, nights_booked=nights_booked, upcoming=upcoming, guest_since=guest_since)
@app.route('/staff')
def staff_dashboard():
    if session.get('user_role') != 'staff':
        return redirect(url_for('login'))
    return render_template('staff_dashboard.html')
@app.route('/admin')
def admin_dashboard():
    if session.get('user_role') != 'admin':
        return redirect(url_for('login'))
    return render_template('admin_dashboard.html')
@app.route('/profile')
def profile():
    if not session.get('user_signed_in') or session.get('user_role') != 'guest':
        return redirect(url_for('login'))
    return render_template('profile.html')
@app.errorhandler(404)
def not_found(_): return render_template('errors/404.html'),404
@app.errorhandler(500)
def server_error(_): return render_template('errors/500.html'),500

if __name__=='__main__': app.run(debug=True)

