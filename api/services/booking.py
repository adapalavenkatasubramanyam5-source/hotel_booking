"""Booking confirmation PDF generation."""

from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _pdf_text(value):
    # The built-in PDF font is WinAnsi; replace unsupported scripts safely.
    return escape(str(value)).encode('latin-1', errors='replace').decode('latin-1')


def create_booking_pdf(booking):
    output = BytesIO()
    document = SimpleDocTemplate(
        output,
        pagesize=A4,
        rightMargin=22 * mm,
        leftMargin=22 * mm,
        topMargin=20 * mm,
        bottomMargin=20 * mm,
        title=f"Booking {booking['reference']}",
        author='Blissful Abodes',
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle('BookingTitle', parent=styles['Title'], textColor=colors.HexColor('#102b3f'), alignment=TA_CENTER)
    body_style = styles['BodyText']
    story = [
        Paragraph('Blissful Abodes', title_style),
        Paragraph('Booking confirmation', ParagraphStyle('SubTitle', parent=styles['Heading2'], alignment=TA_CENTER, textColor=colors.HexColor('#9b7843'))),
        Spacer(1, 8 * mm),
        Paragraph(f"Reference: <b>{_pdf_text(booking['reference'])}</b>", body_style),
        Spacer(1, 4 * mm),
    ]
    details = [
        ('Guest name', booking['guest_name']),
        ('Email', booking['guest_email']),
        ('Mobile', booking['mobile']),
        ('Address', booking['guest_address']),
        ('Room', booking['room_name']),
        ('Check-in', booking['check_in']),
        ('Check-out', booking['check_out']),
        ('Persons', booking['guests']),
        ('Nights', booking['nights']),
        ('Rate per night', f"INR {booking['total'] // max(booking['nights'], 1):,}"),
        ('Estimated total', f"INR {booking['total']:,}"),
        ('Status', 'Reservation saved; no payment has been processed.'),
    ]
    rows = [[Paragraph(f'<b>{_pdf_text(label)}</b>', body_style), Paragraph(_pdf_text(value), body_style)] for label, value in details]
    table = Table(rows, colWidths=[45 * mm, 115 * mm], hAlign='LEFT')
    table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f2f0e9')),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.HexColor('#253442')),
        ('GRID', (0, 0), (-1, -1), .35, colors.HexColor('#e0ddd4')),
        ('VALIGN', (0, 0), (-1, -1), 'TOP'),
        ('LEFTPADDING', (0, 0), (-1, -1), 9),
        ('RIGHTPADDING', (0, 0), (-1, -1), 9),
        ('TOPPADDING', (0, 0), (-1, -1), 8),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
    ]))
    story.extend([table, Spacer(1, 8 * mm), Paragraph('Aadhaar/passport numbers are not included in this confirmation.', styles['Italic'])])
    document.build(story)
    return output.getvalue()
