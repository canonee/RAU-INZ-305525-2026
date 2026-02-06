import os
import uuid
import io
from datetime import date, datetime, timedelta, time  # <-- Rozszerzone importy czasu
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import A6, A4
from reportlab.lib.units import mm
from reportlab.graphics.barcode import code128
from reportlab.graphics import renderPDF
from reportlab.lib import colors

from django.conf import settings
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from email.mime.image import MIMEImage

# Importujemy modele wewnątrz funkcji lub na górze, jeśli nie powoduje to cyklu
from .models import FacilitySettings, ZoneCapacity, Ticket, Maintenance, Reservation

# ----------------------------------------------------------------------
# GENEROWANIE KODU I BILETÓW PDF
# ----------------------------------------------------------------------

def generate_unique_ticket_code():
    """Generuje unikalny kod, np. TICKET-A1B2C3D4"""
    random_part = uuid.uuid4().hex[:8].upper()
    return f"TKT-{random_part}"

def draw_ticket_on_canvas(c, ticket):
    """Rysuje pojedynczy bilet na podanym obiekcie canvas (jedna strona A6)"""
    width, height = A6
    
    # Ramka
    c.setLineWidth(2)
    c.rect(5*mm, 5*mm, width-10*mm, height-10*mm)
    
    # Nagłówek
    c.setFont("Helvetica-Bold", 16)
    c.drawCentredString(width/2, height - 20*mm, "AQUAPARK SYSTEM")
    
    c.setFont("Helvetica", 10)
    c.drawCentredString(width/2, height - 25*mm, "Bilet Wstępu")
    
    # Dane Biletu
    c.setFont("Helvetica", 12)
    y_pos = height - 40*mm
    line_height = 8*mm
    
    zone_display = ticket.get_zone_display()
    type_display = ticket.get_ticket_type_display()
    
    user_info = "Nieznany"
    if ticket.user:
        user_info = ticket.user.email
        if "@pos.aquapark" in user_info:
            user_info = "Zakup w Kasie (POS)"
        
    c.drawString(15*mm, y_pos, f"Klient: {user_info}")
    y_pos -= line_height
    c.drawString(15*mm, y_pos, f"Data wizyty: {str(ticket.date)}")
    y_pos -= line_height
    c.drawString(15*mm, y_pos, f"Strefa: {zone_display}")
    y_pos -= line_height
    
    dur_disp = ticket.get_duration_display() or ""
    c.drawString(15*mm, y_pos, f"Typ: {type_display} ({dur_disp})")
    y_pos -= line_height
    
    purchase_str = ticket.purchase_date.strftime('%Y-%m-%d %H:%M') if ticket.purchase_date else "-"
    c.drawString(15*mm, y_pos, f"Data zakupu: {purchase_str}")
    
    # Kod kreskowy
    barcode_value = ticket.ticket_code
    if not barcode_value:
        barcode_value = "BRAK-KODU"
    
    try:
        barcode = code128.Code128(barcode_value, barHeight=15*mm, barWidth=1.5)
        barcode_x = (width - barcode.width) / 2
        barcode_y = 25*mm
        renderPDF.draw(barcode, c, barcode_x, barcode_y)
    except Exception:
        pass
    
    c.setFont("Helvetica-Bold", 10)
    c.drawCentredString(width/2, 18*mm, barcode_value)
    
    c.showPage()

def generate_pdf_for_tickets(tickets_list):
    """Generuje plik PDF zawierający bilety z listy"""
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A6)
    c.setTitle("Bilety Aquapark")
    
    for ticket in tickets_list:
        draw_ticket_on_canvas(c, ticket)
        
    c.save()
    buffer.seek(0)
    return buffer

# ----------------------------------------------------------------------
# GENEROWANIE RAPORTU A4
# ----------------------------------------------------------------------

def generate_custom_report_pdf(data, sections):
    """
    Generuje raport analityczny A4.
    """
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=A4)
    width, height = A4
    y_pos = height - 20*mm
    
    # Nagłówek Raportu
    c.setFont("Helvetica-Bold", 16)
    c.drawString(20*mm, y_pos, "Raport Analityczny Aquapark System")
    y_pos -= 10*mm
    c.setFont("Helvetica", 10)
    c.drawString(20*mm, y_pos, f"Wygenerowano: {date.today()}")
    c.drawString(20*mm, y_pos - 5*mm, f"Zakres danych: {data.get('period_label', 'Nieznany')}")
    y_pos -= 20*mm

    def check_page_break():
        nonlocal y_pos
        if y_pos < 30*mm:
            c.showPage()
            y_pos = height - 20*mm
            c.setFont("Helvetica", 12)

    c.setFont("Helvetica", 12)

    # 1. STATYSTYKI ŁĄCZNE
    if 'total_stats' in sections:
        c.setFont("Helvetica-Bold", 14)
        c.drawString(20*mm, y_pos, "1. Statystyki Laczne (Od poczatku)")
        y_pos -= 10*mm
        c.setFont("Helvetica", 12)
        c.drawString(25*mm, y_pos, f"Uzytkownicy ogolem: {data.get('total_users', 0)}")
        y_pos -= 6*mm
        c.drawString(25*mm, y_pos, f"Pracownicy: {data.get('total_staff', 0)}")
        y_pos -= 6*mm
        c.drawString(25*mm, y_pos, f"Subskrybenci Newslettera: {data.get('newsletter_total', 0)}")
        y_pos -= 15*mm
        check_page_break()

    # 2. FINANSE I SPRZEDAŻ
    if 'sales_stats' in sections:
        c.setFont("Helvetica-Bold", 14)
        c.drawString(20*mm, y_pos, "2. Sprzedaz i Finanse (Wybrany okres)")
        y_pos -= 10*mm
        c.setFont("Helvetica", 12)
        c.drawString(25*mm, y_pos, f"Sprzedane bilety: {data.get('period_tickets_count', 0)}")
        y_pos -= 6*mm
        
        # --- POPRAWKA BŁĘDU TYPE ERROR ---
        # Konwertujemy wszystko na float przed obliczeniami
        val_theo = float(data.get('revenue_theoretical', 0))
        val_act = float(data.get('revenue_actual', 0))
        
        c.drawString(25*mm, y_pos, f"Przychod rzeczywisty: {val_act:.2f} PLN")
        y_pos -= 6*mm
        c.drawString(25*mm, y_pos, f"Przychod teoretyczny: {val_theo:.2f} PLN")
        y_pos -= 6*mm
        
        diff = val_theo - val_act
        
        c.setFillColor(colors.red)
        c.drawString(25*mm, y_pos, f"Koszt promocji: {diff:.2f} PLN")
        c.setFillColor(colors.black)
        y_pos -= 15*mm
        check_page_break()

    # 3. ROZKŁAD BILETÓW
    if 'ticket_details' in sections:
        c.setFont("Helvetica-Bold", 14)
        c.drawString(20*mm, y_pos, "3. Szczegoly Biletow")
        y_pos -= 10*mm
        c.setFont("Helvetica", 12)
        
        c.drawString(25*mm, y_pos, "Wg Stref:")
        y_pos -= 6*mm
        for zone, count in data.get('zone_stats_dict', {}).items():
            c.drawString(30*mm, y_pos, f"- {zone}: {count}")
            y_pos -= 6*mm
            check_page_break()
        
        y_pos -= 5*mm
        c.drawString(25*mm, y_pos, "Wg Taryfy:")
        y_pos -= 6*mm
        for type_, count in data.get('type_stats_dict', {}).items():
            c.drawString(30*mm, y_pos, f"- {type_}: {count}")
            y_pos -= 6*mm
            check_page_break()
            
        y_pos -= 5*mm
        c.drawString(25*mm, y_pos, "Wg Kanalu Sprzedazy:")
        y_pos -= 6*mm
        c.drawString(30*mm, y_pos, f"- Online: {data.get('channel_online', 0)}")
        y_pos -= 6*mm
        c.drawString(30*mm, y_pos, f"- POS (Kasa): {data.get('channel_pos', 0)}")
        
        y_pos -= 15*mm
        check_page_break()

    # 4. PRACE SERWISOWE
    if 'maintenance_stats' in sections:
        c.setFont("Helvetica-Bold", 14)
        c.drawString(20*mm, y_pos, "4. Prace Serwisowe")
        y_pos -= 10*mm
        c.setFont("Helvetica", 12)
        c.drawString(25*mm, y_pos, f"Dni wylaczone z uzytku: {data.get('maintenance_days', 0)}")
        y_pos -= 6*mm
        c.drawString(25*mm, y_pos, "Wylaczenia wg stref:")
        y_pos -= 6*mm
        for z, c_val in data.get('maintenance_zone_dict', {}).items():
            c.drawString(30*mm, y_pos, f"- {z}: {c_val}")
            y_pos -= 6*mm
            check_page_break()

    c.save()
    buffer.seek(0)
    return buffer

# ----------------------------------------------------------------------
# WYSYŁKA MAILI (HELPER)
# ----------------------------------------------------------------------

def send_html_email(subject, template_name, context, recipient_list, attachment=None, attachment_name="zalacznik.pdf"):
    """Uniwersalna funkcja do wysyłki maili z logo i załącznikiem"""
    html_content = render_to_string(f'email_templates/{template_name}', context)
    
    msg = EmailMultiAlternatives(
        subject=subject,
        body="Twoja przeglądarka nie obsługuje HTML.",
        from_email=settings.DEFAULT_FROM_EMAIL,
        to=recipient_list
    )
    msg.attach_alternative(html_content, "text/html")

    logo_path = os.path.join(settings.BASE_DIR, 'core/static/core/images/logo.png')
    if os.path.exists(logo_path):
        with open(logo_path, 'rb') as f:
            logo_data = f.read()
            logo_image = MIMEImage(logo_data)
            logo_image.add_header('Content-ID', '<logo_img>')
            logo_image.add_header('Content-Disposition', 'inline')
            msg.attach(logo_image)

    if attachment:
        msg.attach(attachment_name, attachment.getvalue(), 'application/pdf')

    try:
        msg.send(fail_silently=True)
    except Exception as e:
        print(f"Błąd wysyłki maila: {e}")

# ----------------------------------------------------------------------
# SILNIK REZERWACJI (DOSTĘPNOŚĆ)
# ----------------------------------------------------------------------

def get_duration_minutes(duration_str):
    """Pomocnik: zamienia string '2h' na int 120"""
    mapping = {
        '30min': 30,
        '1h': 60,
        '2h': 120,
        '3h': 180,
        'all_day': 720 # Zakładamy 12h dla całodniowego
    }
    return mapping.get(duration_str, 60) # Domyślnie 60 min

def check_availability(target_date, zone_slug):
    """
    Sprawdza dostępność slotów godzinowych dla danej daty i strefy.
    Uwzględnia: Bilety indywidualne, Rezerwacje grupowe, Prace serwisowe.
    """
    # 1. Pobierz ustawienia
    settings_obj = FacilitySettings.objects.first()
    if not settings_obj:
        start_h = time(8, 0)
        end_h = time(22, 0)
        interval = 60
    else:
        start_h = settings_obj.start_hour
        end_h = settings_obj.end_hour
        interval = settings_obj.slot_interval

    # 2. Pobierz bazowy limit strefy
    try:
        base_capacity = ZoneCapacity.objects.get(zone=zone_slug).capacity
    except ZoneCapacity.DoesNotExist:
        base_capacity = 50

    # 3. Przygotuj dane do pętli
    dummy_date = date(2000, 1, 1)
    current_dt = datetime.combine(dummy_date, start_h)
    end_dt = datetime.combine(dummy_date, end_h)
    
    # 3a. Pobierz BILETY (tylko te, które mają zdefiniowany czas)
    tickets = Ticket.objects.filter(
        date=target_date, 
        zone=zone_slug, 
        status='active',
        start_time__isnull=False
    )

    # 3b. Pobierz REZERWACJE GRUPOWE (np. Szkoły pływania)
    reservations = Reservation.objects.filter(
        date=target_date,
        zone=zone_slug
    )

    # 3c. Pobierz PRACE SERWISOWE (Maintenance)
    # Maintenance używa DateTime, więc musimy sprawdzić czy zakresy się nakładają na target_date
    # Tworzymy zakres daty target_date (początek i koniec dnia)
    day_start = datetime.combine(target_date, time(0, 0))
    day_end = datetime.combine(target_date, time(23, 59))
    
    maintenances = Maintenance.objects.filter(
        zone=zone_slug,
        start_date__lte=day_end, # Zaczyna się przed końcem dnia
        end_date__gte=day_start  # Kończy się po początku dnia
    )

    slots = []
    
    # 4. Pętla po slotach
    while current_dt < end_dt:
        slot_time = current_dt.time()
        
        # Koniec slotu (dla logiki przedziałów)
        slot_start_dt = current_dt # dummy date + godzina slotu
        slot_end_dt = current_dt + timedelta(minutes=interval)
        
        # --- KROK A: SPRAWDŹ PRACE SERWISOWE (PRIORYTET) ---
        is_maintenance = False
        
        # Musimy zmapować dummy_date slotu na RZECZYWISTĄ datę target_date dla porównania z maintenance
        real_slot_start = datetime.combine(target_date, slot_time)
        real_slot_end = real_slot_start + timedelta(minutes=interval)
        
        for m in maintenances:
            # Sprawdzamy czy maintenance nachodzi na ten slot
            # (Start M < Koniec Slotu) AND (Koniec M > Start Slotu)
            # Używamy offset-naive datetime dla maintenance, jeśli w settings USE_TZ=False, 
            # w przeciwnym razie trzeba uważać na strefy czasowe. Tu zakładamy naive.
            m_start = m.start_date.replace(tzinfo=None) if m.start_date.tzinfo else m.start_date
            m_end = m.end_date.replace(tzinfo=None) if m.end_date.tzinfo else m.end_date
            
            if m_start < real_slot_end and m_end > real_slot_start:
                is_maintenance = True
                break
        
        if is_maintenance:
            slots.append({
                'hour': slot_time.strftime('%H:%M'),
                'free': 0,
                'total': base_capacity,
                'status': 'maintenance' # Front-end powinien to obsłużyć (np. kolor szary + napis Serwis)
            })
            current_dt += timedelta(minutes=interval)
            continue # Przechodzimy do następnego slotu

        # --- KROK B: SPRAWDŹ REZERWACJE GRUPOWE ---
        current_capacity_limit = base_capacity
        reserved_seats_count = 0
        
        for r in reservations:
            # Mapujemy godziny rezerwacji na dummy_date do porównań
            r_start = datetime.combine(dummy_date, r.start_time)
            r_end = datetime.combine(dummy_date, r.end_time)
            
            # Czy rezerwacja nachodzi na slot?
            if r_start < slot_end_dt and r_end > slot_start_dt:
                reserved_seats_count += r.reserved_seats

        # Odejmujemy miejsca grupowe od limitu
        effective_capacity = base_capacity - reserved_seats_count
        if effective_capacity < 0: effective_capacity = 0

        # --- KROK C: ZLICZ BILETY INDYWIDUALNE ---
        occupied_by_tickets = 0
        for t in tickets:
            t_start = datetime.combine(dummy_date, t.start_time)
            minutes = get_duration_minutes(t.duration)
            t_end = t_start + timedelta(minutes=minutes)
            
            # Czy bilet nachodzi na slot?
            if t_start < slot_end_dt and t_end > slot_start_dt:
                occupied_by_tickets += 1

        # --- FINALNE WYLICZENIE ---
        free_spots = effective_capacity - occupied_by_tickets
        if free_spots < 0: free_spots = 0 # Safety net
        
        status = 'available'
        if free_spots == 0:
            status = 'full'
        elif free_spots <= 10:
            status = 'last_spots'

        slots.append({
            'hour': slot_time.strftime('%H:%M'),
            'free': free_spots,
            'total': base_capacity,
            'reserved_groups': reserved_seats_count, # Debug info (opcjonalne)
            'status': status
        })

        # Przeskok do kolejnego slotu
        current_dt += timedelta(minutes=interval)

    return slots

def get_current_occupancy():
    """
    Zwraca słownik z obłożeniem dla każdej strefy na chwilę obecną.
    Format: {'pool': {'current': 10, 'max': 100, 'percent': 10}, ...}
    """
    now = datetime.now()
    current_time = now.time()
    today = now.date()
    
    occupancy = {}
    
    # Pobieramy wszystkie strefy
    zones = ZoneCapacity.objects.all()
    
    for z in zones:
        # Liczymy aktywne bilety, które "trwają" w tej chwili
        # Warunek: data dzisiejsza ORAZ (start <= teraz ORAZ koniec > teraz)
        active_count = Ticket.objects.filter(
            date=today,
            zone=z.zone,
            status='active',
            start_time__lte=current_time,
            end_time__gt=current_time
        ).count()
        
        # Obliczamy procent
        percent = int((active_count / z.capacity) * 100) if z.capacity > 0 else 100
        
        occupancy[z.zone] = {
            'name': z.get_zone_display(),
            'current': active_count,
            'max': z.capacity,
            'percent': percent,
            'is_full': active_count >= z.capacity
        }
        
    return occupancy