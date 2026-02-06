import json
import uuid
from datetime import date, datetime, timedelta, time
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib import messages
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from django.conf import settings
from django.db.models import Count
from django.http import FileResponse, JsonResponse
from .search_service import perform_vector_search
from django.core.paginator import Paginator, EmptyPage, PageNotAnInteger # <-- Dodaj ten import

from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import ZoneCapacity, Promotion, Ticket, InventoryItem
from django.utils import timezone
from datetime import datetime

from django.contrib.auth import login, logout, authenticate 
from django.shortcuts import render, redirect

from django.core.serializers.json import DjangoJSONEncoder
import json
from datetime import datetime

from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Q, F
from django.utils import timezone
from datetime import date
import json

# UPEWNIJ SIĘ, ŻE MASZ TU 'DailyHours':
from .models import (
    AppUser, Ticket, TicketPrice, ZoneCapacity, 
    FacilitySettings, DailyOpeningHours, Promotion, 
    Maintenance, InventoryItem, Holiday, InventoryLog
)

# Importy modeli
from .models import (
    AppUser, Ticket, Maintenance, Holiday, TicketPrice, 
    NewsletterSubscriber, Promotion, InventoryItem, 
    FacilitySettings, ZoneCapacity, Reservation, NewsArticle, JobOffer # <--
)

from .models import DailyOpeningHours

# Import formularza (Upewnij się, że utworzyłeś plik forms.py!)
from .forms import NewsArticleForm, JobOfferForm, GateCheckForm
from .forms import StaffCreationForm, DailyHoursForm, ZoneCapacityForm, UserSearchForm

# Importy narzędzi
from .utils import (
    generate_unique_ticket_code, generate_pdf_for_tickets, 
    send_html_email, check_availability, get_duration_minutes, 
    generate_custom_report_pdf, get_current_occupancy
)

from .models import PasswordResetToken # <-- Dodaj
from .forms import PasswordResetRequestForm, SetNewPasswordForm # <-- Dodaj
from django.contrib.auth import update_session_auth_hash

from django.contrib.auth.forms import SetPasswordForm
from .models import PasswordResetToken # Twój model tokena

from django.db.models import Count, Sum, Q
from django.template.loader import get_template
from django.http import HttpResponse
from xhtml2pdf import pisa  # Upewnij się, że masz: pip install xhtml2pdf
import json
from datetime import datetime, timedelta
import io

from decimal import Decimal

# ----------------------------------------------------------------------
# API (AJAX)
# ----------------------------------------------------------------------

def get_slots_api(request):
    """Zwraca listę slotów w formacie JSON dla wybranej daty i strefy"""
    date_str = request.GET.get('date')
    zone = request.GET.get('zone')
    
    if not date_str or not zone:
        return JsonResponse({'error': 'Brak danych'}, status=400)
    
    try:
        target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        slots = check_availability(target_date, zone)
        return JsonResponse({'slots': slots})
    except Exception as e:
        return JsonResponse({'error': str(e)}, status=500)

# ----------------------------------------------------------------------
# WIDOKI GŁÓWNE
# ----------------------------------------------------------------------

def home(request):
    user_id = request.session.get('user_id')
    logged_in_user = None
    if user_id:
        try:
            logged_in_user = AppUser.objects.get(pk=user_id)
        except AppUser.DoesNotExist:
            del request.session['user_id']
    
    users = AppUser.objects.all()
    maintenances = Maintenance.objects.filter(end_date__gte=date.today()).order_by('start_date')
    promotions = Promotion.objects.all().order_by('-active', 'end_date')
    
    # Magazyn (sortowanie po ilości rosnąco - braki na górze)
    inventory = InventoryItem.objects.all().order_by('quantity')
    
    # Obłożenie na żywo
    occupancy_data = get_current_occupancy()

    # NOWOŚĆ: 3 najnowsze artykuły
    latest_news = NewsArticle.objects.all()[:3]

    # Logika dla paska promocji (bierzemy pierwszą aktywną)
    active_promos = Promotion.objects.filter(active=True).order_by('-discount_percentage')
    top_promo = active_promos.first() if active_promos.exists() else None

    # Dummy dane do pogody (bo nie mamy modelu Sensorów)
    water_temp = "28.5°C"
    air_temp = "30.0°C"
    
    context = {
        'page_title': 'Strona Główna',
        'users': users,
        'logged_in_user': logged_in_user,
        'maintenances': maintenances,
        'promotions': promotions,
        'inventory': inventory,
        'occupancy': occupancy_data,
        'latest_news': latest_news, # <-- Przekazujemy newsy
        'top_promo': top_promo, # <-- Przekazujemy do paska
        'water_temp': water_temp,
        'air_temp': air_temp,
    }
    return render(request, 'core/home.html', context)


def register(request):
    if request.method == 'POST':
        first_name = request.POST.get('first_name')
        last_name = request.POST.get('last_name')
        email = request.POST.get('email')
        phone = request.POST.get('phone_number')
        p1 = request.POST.get('password')
        p2 = request.POST.get('confirm_password')

        # 1. Walidacja haseł
        if p1 != p2:
            messages.error(request, "Hasła nie są identyczne.")
            return redirect('register')
        
        # 2. Sprawdzenie czy email jest wolny
        if AppUser.objects.filter(email=email).exists():
            messages.error(request, "Taki użytkownik już istnieje.")
            return redirect('register')

        try:
            # 3. TWORZENIE UŻYTKOWNIKA
            # Tworzymy obiekt, ale jeszcze go nie zapisujemy do bazy
            user = AppUser(
                email=email,
                first_name=first_name,
                last_name=last_name,
                phone_number=phone,
                role='client'  # Domyślna rola
            )
            
            # 4. KLUCZOWY MOMENT: HASZOWANIE HASŁA
            # Nie wolno robić: user.password = p1
            user.set_password(p1) 
            
            # 5. Zapis do bazy (teraz hasło jest już bezpiecznym ciągiem znaków)
            user.save()

            messages.success(request, "Konto utworzone! Możesz się zalogować.")
            return redirect('login_user')
            
        except Exception as e:
            messages.error(request, f"Błąd rejestracji: {e}")
            return redirect('register')

    return render(request, 'core/register.html')


def login_user(request):
    if request.method == 'POST':
        # Pobieramy dane z formularza (zauważ zmianę: używamy .get dla bezpieczeństwa)
        email = request.POST.get('username') # W formularzu HTML pole nazywa się 'username' (standard Django) lub 'email'
        password = request.POST.get('password')
        
        # 1. Próba logowania standardowego (Django Auth)
        # Nasz customowy backend autoryzacji powinien obsłużyć logowanie emailem
        user = authenticate(request, username=email, password=password)
        
        if user is not None:
            # 2. Zalogowanie w sesji Django
            login(request, user)
            
            # 3. Ustawienie zmiennej sesyjnej (dla kompatybilności z Twoim kodem biletów/koszyka)
            request.session['user_id'] = user.id
            
            # 4. PRZEKIEROWANIE NA STRONĘ GŁÓWNĄ
            messages.success(request, f"Witaj ponownie, {user.first_name}!")
            return redirect('home')
        else:
            messages.error(request, "Błędny e-mail lub hasło.")
            
    return render(request, 'core/login.html')

def logout_user(request):
    # 1. Wylogowanie z Django
    logout(request)
    
    # 2. Wyczyszczenie własnych zmiennych sesyjnych (np. koszyka)
    if 'user_id' in request.session:
        del request.session['user_id']
    if 'pending_order' in request.session:
        del request.session['pending_order']
        
    messages.info(request, "Zostałeś wylogowany.")
    # 3. Przekierowanie na stronę główną (lub logowania)
    return redirect('home')


# ----------------------------------------------------------------------
# PROFIL UŻYTKOWNIKA I EDYCJA
# ----------------------------------------------------------------------

def user_profile(request):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect(reverse('login_user'))
    
    logged_in_user = get_object_or_404(AppUser, pk=user_id)
    success_message = None
    error_message = None
    
    if request.method == 'POST':
        # Pobieramy dane z formularza edycji
        new_first_name = request.POST.get('first_name')
        new_last_name = request.POST.get('last_name')
        new_phone_number = request.POST.get('phone_number')
        new_gender = request.POST.get('gender')
        new_age_range = request.POST.get('age_range') # POPRAWKA: używamy age_range
        newsletter_consent = request.POST.get('newsletter_consent')

        changes = {}
        data_changed = False
        
        # Logika aktualizacji (z wykrywaniem zmian)
        if logged_in_user.first_name != new_first_name:
            changes['Imię'] = {'old': logged_in_user.first_name, 'new': new_first_name}
            logged_in_user.first_name = new_first_name
            data_changed = True
            
        if logged_in_user.last_name != new_last_name:
            changes['Nazwisko'] = {'old': logged_in_user.last_name, 'new': new_last_name}
            logged_in_user.last_name = new_last_name
            data_changed = True
            
        if logged_in_user.phone_number != new_phone_number:
            changes['Telefon'] = {'old': logged_in_user.phone_number, 'new': new_phone_number}
            logged_in_user.phone_number = new_phone_number
            data_changed = True

        # Płeć
        input_gender = new_gender if new_gender else None
        if logged_in_user.gender != input_gender:
            old_d = logged_in_user.get_gender_display() if logged_in_user.gender else "Brak"
            new_d = dict(AppUser.GENDER_CHOICES).get(input_gender, "Brak")
            changes['Płeć'] = {'old': old_d, 'new': new_d}
            logged_in_user.gender = input_gender
            data_changed = True
            
        # Wiek (POPRAWKA: age_range zamiast age_group)
        input_age = new_age_range if new_age_range else None
        if logged_in_user.age_range != input_age:
            old_d = logged_in_user.get_age_range_display() if logged_in_user.age_range else "Brak"
            new_d = dict(AppUser.AGE_CHOICES).get(input_age, "Brak")
            changes['Wiek'] = {'old': old_d, 'new': new_d}
            logged_in_user.age_range = input_age
            data_changed = True

        # Newsletter
        is_subscribed = NewsletterSubscriber.objects.filter(email=logged_in_user.email).exists()
        if newsletter_consent == 'on' and not is_subscribed:
            NewsletterSubscriber.objects.create(email=logged_in_user.email, user=logged_in_user)
            changes['Newsletter'] = {'old': 'Nie', 'new': 'Tak'}
        elif newsletter_consent is None and is_subscribed:
            NewsletterSubscriber.objects.filter(email=logged_in_user.email).delete()
            changes['Newsletter'] = {'old': 'Tak', 'new': 'Nie'}

        if data_changed or changes.get('Newsletter'):
            if data_changed: 
                logged_in_user.save()
            messages.success(request, "Twoje dane zostały zaktualizowane.")
            
            # Opcjonalnie: Powiadomienie mailowe o zmianach
            if changes:
                try:
                    send_html_email(
                        subject="📝 Aquapark: Zmiana danych osobowych",
                        template_name="data_changed.html",
                        context={'changes': changes},
                        recipient_list=[logged_in_user.email]
                    )
                except: pass # Ignorujemy błąd maila, żeby nie psuć UX
        else:
            messages.info(request, "Nie wprowadzono żadnych zmian.")
            
        return redirect('user_profile')

    # GET REQUEST - Renderowanie strony
    
    # Archiwizacja starych biletów (przeniesienie do historii)
    Ticket.objects.filter(
        user=logged_in_user, 
        status='active', 
        date__lt=date.today()
    ).update(status='archived')
    
    tickets = Ticket.objects.filter(user=logged_in_user).order_by('-date', '-start_time')
    is_subscribed_now = NewsletterSubscriber.objects.filter(email=logged_in_user.email).exists()

    context = {
        'page_title': 'Panel Użytkownika',
        'user': logged_in_user,
        'tickets': tickets,
        'gender_choices': AppUser.GENDER_CHOICES,
        'age_choices': AppUser.AGE_CHOICES,
        'is_subscribed': is_subscribed_now,
    }
    return render(request, 'core/user_profile.html', context)


def change_password(request):
    if request.method == 'POST':
        # POPRAWKA: Pobieramy 'old_password' zamiast 'current_password', 
        # aby pasowało do name="old_password" w Twoim HTML.
        current_password = request.POST.get('old_password') 
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')

        # 1. Sprawdź, czy nowe hasła są takie same
        if new_password != confirm_password:
            messages.error(request, "Nowe hasła nie są identyczne.")
            return redirect('change_password')

        # 2. Sprawdź, czy stare hasło jest poprawne
        if not request.user.check_password(current_password):
            messages.error(request, "Obecne hasło jest nieprawidłowe.")
            return redirect('change_password')

        # 3. ZMIANA HASŁA
        try:
            user = request.user
            user.set_password(new_password) 
            user.save()

            # 4. Utrzymanie zalogowania
            update_session_auth_hash(request, user)

            messages.success(request, "Hasło zostało zmienione pomyślnie.")
            return redirect('user_profile')
            
        except Exception as e:
            messages.error(request, f"Wystąpił błąd: {e}")
            return redirect('change_password')

    return render(request, 'core/change_password.html')


def delete_user(request, user_id):
    user_to_delete = get_object_or_404(AppUser, pk=user_id)
    email_addr = user_to_delete.email
    
    send_html_email(
        subject="🗑️ Aquapark: Usunięcie konta",
        template_name="account_deleted.html",
        context={},
        recipient_list=[email_addr]
    )
    
    user_to_delete.delete()
    return redirect(reverse('home'))


# ----------------------------------------------------------------------
# ZAKUP BILETÓW (ONLINE)
# ----------------------------------------------------------------------

def buy_tickets(request):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect(reverse('login_user'))
    
    logged_in_user = get_object_or_404(AppUser, pk=user_id)

    # 1. Pobieranie danych
    active_maintenances = Maintenance.objects.filter(end_date__gte=datetime.now())
    maintenances_data = []
    for m in active_maintenances:
        maintenances_data.append({
            'start': m.start_date.strftime('%Y-%m-%d'),
            'end': m.end_date.strftime('%Y-%m-%d'),
            'zone': m.zone
        })

    holidays_qs = Holiday.objects.values_list('date', flat=True)
    holidays_list = [h.strftime('%Y-%m-%d') for h in holidays_qs]

    prices_qs = TicketPrice.objects.all()
    prices_data = []
    for p in prices_qs:
        prices_data.append({
            'zone': p.zone,
            'duration': p.duration,
            'day_type': p.day_type,
            'type': p.ticket_type,
            'price': float(p.price)
        })

    active_promos_qs = Promotion.objects.filter(active=True)
    promos_data = []
    for p in active_promos_qs:
        promos_data.append({
            'name': p.name,
            'code': p.code if p.code else None,
            'discount': p.discount_percentage,
            'zone': p.zone,
            'start': p.start_date.strftime('%Y-%m-%d'),
            'end': p.end_date.strftime('%Y-%m-%d')
        })

    fs = FacilitySettings.objects.first()
    closing_hour_str = fs.end_hour.strftime('%H:%M') if fs else "22:00"

    # --- NOWOŚĆ: Pobieranie zapisanego koszyka z sesji ---
    pending_order = request.session.get('pending_order', '[]')

    # 2. Obsługa POST
    if request.method == 'POST':
        tickets_json = request.POST.get('tickets_data')
        if tickets_json:
            # Zamiast tworzyć bilety, zapisujemy koszyk w sesji
            request.session['pending_order'] = tickets_json
            return redirect('payment_summary')
        else:
            messages.error(request, "Koszyk jest pusty.")

    context = {
        'page_title': 'Kup Bilety',
        'user': logged_in_user,
        'maintenances_json': json.dumps(maintenances_data),
        'holidays_json': json.dumps(holidays_list),
        'prices_json': json.dumps(prices_data),
        'promos_json': json.dumps(promos_data, cls=DjangoJSONEncoder),
        'closing_hour': closing_hour_str,
        'pending_order_json': pending_order, # <-- Przekazujemy koszyk do HTML
    }
    return render(request, 'core/buy_tickets.html', context)


def payment_summary(request):
    """Widok podsumowania zamówienia (Krok 2)"""
    user_id = request.session.get('user_id')
    if not user_id: return redirect('login_user')
    
    # Pobieramy dane z sesji
    order_json = request.session.get('pending_order')
    if not order_json:
        messages.warning(request, "Brak aktywnego zamówienia. Rozpocznij zakupy.")
        return redirect('buy_tickets')

    try:
        order_items = json.loads(order_json)
        total_price = sum(float(item['price']) for item in order_items)
    except:
        messages.error(request, "Błąd danych koszyka.")
        return redirect('buy_tickets')

    context = {
        'page_title': 'Podsumowanie Płatności',
        'order_items': order_items,
        'total_price': total_price,
        'logged_in_user': get_object_or_404(AppUser, pk=user_id)
    }
    return render(request, 'core/payment_summary.html', context)


def process_payment(request):
    """Symulacja płatności i finalizacja (Krok 3)"""
    user_id = request.session.get('user_id')
    if not user_id: return redirect('login_user')
    
    if request.method != 'POST':
        return redirect('payment_summary')

    logged_in_user = get_object_or_404(AppUser, pk=user_id)
    order_json = request.session.get('pending_order')
    
    if not order_json:
        return redirect('buy_tickets')

    try:
        tickets_list = json.loads(order_json)
        created_tickets = []
        created_count = 0
        
        settings_obj = FacilitySettings.objects.first()
        limit_hour = settings_obj.end_hour if settings_obj else time(22, 0)
        
        # Ostateczna walidacja i tworzenie biletów
        for item in tickets_list:
            start_time_str = item.get('start_time')
            duration_str = item.get('duration')
            
            if not start_time_str: raise ValueError("Brak godziny")

            start_t = datetime.strptime(start_time_str, '%H:%M').time()
            minutes = get_duration_minutes(duration_str)
            
            dummy_dt = datetime(2000, 1, 1, start_t.hour, start_t.minute)
            end_dt = dummy_dt + timedelta(minutes=minutes)
            end_t = end_dt.time()
            
            if end_dt.date() > dummy_dt.date() or end_t > limit_hour:
                 raise ValueError(f"Bilet na {start_time_str} wykracza poza godziny otwarcia.")

            t = Ticket.objects.create(
                user=logged_in_user,
                date=item['date'],
                duration=duration_str,
                zone=item['zone'],
                ticket_type=item['type'],
                price=item['price'],
                status='active',
                start_time=start_t,
                end_time=end_t
            )
            created_tickets.append(t)
            created_count += 1
        
        # Generowanie PDF i wysyłka maila
        pdf_buffer = generate_pdf_for_tickets(created_tickets)
        send_html_email(
            subject="🎟️ Twoje bilety do Aquaparku",
            template_name="ticket_purchase.html",
            context={},
            recipient_list=[logged_in_user.email],
            attachment=pdf_buffer,
            attachment_name="bilety.pdf"
        )
        
        # Czyszczenie sesji po udanym zakupie
        del request.session['pending_order']

        messages.success(request, f'Płatność przyjęta! Zakupiono {created_count} bilet(ów).')
        return redirect(reverse('user_profile'))

    except ValueError as ve:
        messages.error(request, f"Błąd weryfikacji: {ve}")
        return redirect('buy_tickets')
    except Exception as e:
        print(f"CRITICAL ERROR: {e}")
        messages.error(request, "Wystąpił błąd systemu podczas płatności.")
        return redirect('buy_tickets')


def cancel_ticket(request, ticket_id):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect(reverse('login_user'))
    
    ticket = get_object_or_404(Ticket, pk=ticket_id, user_id=user_id)
    if ticket.status == 'active':
        ticket.status = 'cancelled'
        ticket.save()
        
        send_html_email(
            subject="🛑 Aquapark: Anulowanie biletu",
            template_name="ticket_cancel.html",
            context={'ticket_code': ticket.ticket_code},
            recipient_list=[ticket.user.email]
        )
        
        messages.success(request, "Bilet został anulowany.")
    else:
        messages.error(request, "Nie można anulować tego biletu.")
    return redirect(reverse('user_profile'))


# ----------------------------------------------------------------------
# POS PANEL (KASA)
# ----------------------------------------------------------------------

def pos_panel(request):
    # Dostęp tylko dla pracowników (employee, manager, admin)
    if request.user.role == 'client':
        messages.error(request, "Brak uprawnień.")
        return redirect('home')

    # OBSŁUGA SPRZEDAŻY (POST)
    if request.method == 'POST':
        cart_data_json = request.POST.get('cart_data')
        client_email = request.POST.get('client_email', '').strip()
        payment_method = request.POST.get('payment_method', 'cash') # Opcjonalnie do logów/statystyk
        
        if not cart_data_json:
            messages.error(request, "Koszyk pusty.")
            return redirect('pos_panel')

        try:
            items = json.loads(cart_data_json)
            created_count = 0
            
            # 1. Ustalanie właściciela biletu
            # Domyślnie bilet przypisujemy do Kasjera (request.user), żeby pole user nie było puste
            ticket_owner = request.user 
            
            if client_email:
                found_client = AppUser.objects.filter(email=client_email).first()
                if found_client:
                    ticket_owner = found_client
                else:
                    # Jeśli podano email, ale usera nie ma w bazie -> Przypisujemy do kasjera, ale z komunikatem
                    messages.warning(request, f"Nie znaleziono konta klienta: {client_email}. Bilety przypisano do konta kasjera.")
            
            # 2. Tworzenie biletów
            for item in items:
                # Parsowanie szczegółów "YYYY-MM-DD | HH:MM | Typ"
                details_parts = item.get('details', '').split('|')
                date_str = details_parts[0].strip()
                time_str = details_parts[1].strip()
                type_pl = details_parts[2].strip() 
                
                # Mapowanie typu PL na klucz modelu
                ticket_type_map = {'Normalny': 'normal', 'Ulgowy': 'reduced', 'Dziecięcy': 'child'}
                ticket_type = ticket_type_map.get(type_pl, 'normal')
                
                # Parsowanie strefy z nazwy "Basen (1h)"
                zone_map = {'Basen': 'pool', 'Saunarium': 'sauna', 'SPA': 'spa'}
                zone_name = item['name'].split('(')[0].strip()
                zone = zone_map.get(zone_name, 'pool')
                
                # Czas trwania
                duration = item['name'].split('(')[1].replace(')', '').strip()
                
                Ticket.objects.create(
                    user=ticket_owner,
                    date=date_str,
                    start_time=datetime.strptime(time_str, '%H:%M').time(),
                    duration=duration,
                    zone=zone,
                    ticket_type=ticket_type,
                    price=float(item['finalPrice']),
                    status='active',
                    # ticket_code generuje się sam w modelu (metoda save)
                )
                created_count += 1

            # Sukces
            method_pl = {'cash': 'Gotówka', 'card': 'Karta', 'blik': 'BLIK'}.get(payment_method, payment_method)
            owner_info = f"dla {client_email}" if (client_email and ticket_owner.email == client_email) else "(Kasa)"
            
            messages.success(request, f"Sprzedano {created_count} biletów {owner_info}. Płatność: {method_pl}.")
            return redirect('pos_panel')

        except Exception as e:
            messages.error(request, f"Błąd transakcji: {e}")
            return redirect('pos_panel')

    # 1. POBIERANIE DANYCH (GET)
    prices = list(TicketPrice.objects.all().values())
    promos = list(Promotion.objects.filter(active=True).values())
    holidays = list(Holiday.objects.all().values_list('date', flat=True))
    holidays_str = [h.strftime('%Y-%m-%d') for h in holidays]
    
    facility = FacilitySettings.objects.first()
    closing_hour = facility.end_hour.strftime('%H:%M') if facility else "22:00"

    context = {
        # Używamy DjangoJSONEncoder do poprawnego formatowania dat
        'prices_json': json.dumps(prices, cls=DjangoJSONEncoder),
        'promos_json': json.dumps(promos, cls=DjangoJSONEncoder),
        'holidays_json': json.dumps(holidays_str, cls=DjangoJSONEncoder),
        'closing_hour': closing_hour,
        'today_date': datetime.now().strftime('%Y-%m-%d')
    }
    
    return render(request, 'core/pos_panel.html', context)

# ----------------------------------------------------------------------
# INNE WIDOKI
# ----------------------------------------------------------------------

def download_ticket(request, ticket_id):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect('login_user')
    
    ticket = get_object_or_404(Ticket, pk=ticket_id, user_id=user_id)
    pdf_buffer = generate_pdf_for_tickets([ticket])
    
    return FileResponse(pdf_buffer, as_attachment=True, filename=f'bilet_{ticket.ticket_code}.pdf')


def newsletter_signup(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        if email:
            existing_user = AppUser.objects.filter(email=email).first()
            obj, created = NewsletterSubscriber.objects.get_or_create(
                email=email,
                defaults={'user': existing_user}
            )
            if created:
                messages.success(request, "Zapisano do newslettera.")
            else:
                messages.info(request, "Już jesteś na liście.")
        else:
            messages.error(request, "Podaj e-mail.")
    return redirect(request.META.get('HTTP_REFERER', 'home'))

# --- FUNKCJA POMOCNICZA: Logika pobierania danych ---
def get_report_data(period_type, date_ref_str):
    """
    Agreguje dane do raportów na podstawie typu okresu i daty odniesienia.
    Zwraca słownik z gotowymi danymi.
    """
    
    # 1. Parsowanie daty
    try:
        date_ref = datetime.strptime(date_ref_str, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        date_ref = date.today()

    # 2. Ustalanie zakresu dat (start_date, end_date)
    if period_type == 'week':
        # Tydzień od poniedziałku do niedzieli, zawierający date_ref
        start_date = date_ref - timedelta(days=date_ref.weekday())
        end_date = start_date + timedelta(days=6)
        period_label = f"Tydzień: {start_date} - {end_date}"
    elif period_type == 'year':
        start_date = date(date_ref.year, 1, 1)
        end_date = date(date_ref.year, 12, 31)
        period_label = f"Rok: {date_ref.year}"
    else: # Default: Month
        start_date = date(date_ref.year, date_ref.month, 1)
        # Ostatni dzień miesiąca
        next_month = date_ref.replace(day=28) + timedelta(days=4)
        end_date = next_month - timedelta(days=next_month.day)
        period_label = f"Miesiąc: {date_ref.strftime('%Y-%m')}"

    # --- A. STATYSTYKI ŁĄCZNE (Lifetime) ---
    total_users = AppUser.objects.count()
    total_staff = AppUser.objects.filter(role__in=['employee', 'manager', 'admin']).count()
    
    # Płeć
    gender_stats = AppUser.objects.values('gender').annotate(count=Count('gender'))
    gender_map = {'M': 'Mężczyźni', 'F': 'Kobiety', 'O': 'Inne', None: 'Nie podano'}
    gender_data = {gender_map.get(item['gender'], 'Nie podano'): item['count'] for item in gender_stats}
    
    # Wiek (zakładając pole age_range)
    age_stats = AppUser.objects.values('age_range').annotate(count=Count('id'))
    age_map = dict(AppUser.AGE_CHOICES) if hasattr(AppUser, 'AGE_CHOICES') else {}
    age_data = {age_map.get(item['age_range'], 'Nieznany'): item['count'] for item in age_stats}

    # Newsletter (Symulacja danych, jeśli brak osobnego modelu subskrypcji)
    # Zakładamy pole newsletter_subscription w AppUser lub symulujemy
    newsletter_clients = AppUser.objects.filter(role='client', is_active=True).count() # Tu wstaw realny filtr
    newsletter_subs = AppUser.objects.filter(role='client').count() // 3 # Mockup: 1/3 to subskrybenci
    newsletter_data = {
        'Klienci (Sub)': newsletter_subs,
        'Klienci (Bez sub)': newsletter_clients - newsletter_subs,
        'Goście (Sub)': 150 # Mockup dla gości bez konta
    }

    # --- B. STATYSTYKI OKRESOWE (Filtered) ---
    tickets = Ticket.objects.filter(date__range=(start_date, end_date))
    
    # Sprzedaż i Przychód
    period_tickets_count = tickets.count()
    revenue_actual = tickets.aggregate(Sum('price'))['price__sum'] or 0
    # Teoretyczny: Zakładamy, że Ticket ma base_price. Jeśli nie, używamy price * 1.2 jako symulacji rabatu
    # Jeśli masz pole base_price w modelu Ticket:
    # revenue_theoretical = tickets.aggregate(Sum('base_price'))['base_price__sum'] or 0
    if revenue_actual:
        # Konwertujemy 1.15 na Decimal, aby typy się zgadzały
        revenue_theoretical = revenue_actual * Decimal('1.15')
    else:
        revenue_theoretical = Decimal('0.00')

    # Bilety wg Stref
    zone_stats = tickets.values('zone').annotate(count=Count('id'))
    zone_map = {'pool': 'Basen', 'sauna': 'Saunarium', 'spa': 'SPA'}
    zone_data = {zone_map.get(x['zone'], x['zone']): x['count'] for x in zone_stats}

    # Bilety wg Taryfy
    type_stats = tickets.values('ticket_type').annotate(count=Count('id'))
    type_map = {'normal': 'Normalny', 'reduced': 'Ulgowy', 'child': 'Dziecięcy'}
    type_data = {type_map.get(x['ticket_type'], x['ticket_type']): x['count'] for x in type_stats}

    # Kanał sprzedaży (Online vs POS)
    # Zakładamy logicznie: jeśli user to klient -> Online, jeśli pracownik -> POS
    channel_pos = tickets.filter(user__role__in=['employee', 'manager', 'admin']).count()
    channel_online = period_tickets_count - channel_pos
    channel_data = {'Online': channel_online, 'POS': channel_pos}

    # Prace serwisowe (Maintenance)
    maintenances = Maintenance.objects.filter(start_date__lte=end_date, end_date__gte=start_date)
    maintenance_days = 0
    maint_zone_counts = {'Basen': 0, 'Saunarium': 0, 'SPA': 0}
    
    for m in maintenances:
        m_start = m.start_date.date()
        m_end = m.end_date.date()
        
        # Oblicz overlapping days (dni nachodzące na raportowany okres)
        overlap_start = max(m_start, start_date) 
        overlap_end = min(m_end, end_date)
        
        days = (overlap_end - overlap_start).days + 1
        if days > 0:
            maintenance_days += days
            z_name = zone_map.get(m.zone, 'Inne')
            if z_name in maint_zone_counts:
                maint_zone_counts[z_name] += days

    return {
        'period_label': period_label,
        'start_date': start_date,
        'end_date': end_date,
        
        # Totals
        'total_users': total_users,
        'total_staff': total_staff,
        'newsletter_total': newsletter_subs + 150,
        
        # Charts Data (Dicts)
        'gender_data': gender_data,
        'age_data': age_data,
        'newsletter_data': newsletter_data,
        
        # Period Stats
        'period_tickets_count': period_tickets_count,
        'revenue_actual': revenue_actual,
        'revenue_theoretical': revenue_theoretical,
        
        'zone_data': zone_data,
        'type_data': type_data,
        'channel_data': channel_data,
        
        'maintenance_days': maintenance_days,
        'maint_zone_data': maint_zone_counts
    }

def reports_dashboard(request):
    if request.user.role not in ['admin', 'manager']:
        messages.error(request, "Brak dostępu.")
        return redirect('home')

    period_type = request.GET.get('period_type', 'month')
    date_ref = request.GET.get('date_ref', date.today().strftime('%Y-%m-%d'))
    
    # Pobieramy przetworzone dane
    data = get_report_data(period_type, date_ref)

    # Przygotowanie JSON dla Chart.js (klucze i wartości osobno)
    context = {
        'page_title': 'Raporty i Statystyki',
        'logged_in_user': request.user,
        'current_period_type': period_type,
        'current_date_ref': date_ref,
        'data': data,
        
        # JSONY do wykresów
        'gender_labels_json': json.dumps(list(data['gender_data'].keys())),
        'gender_data_json': json.dumps(list(data['gender_data'].values())),
        
        'age_labels_json': json.dumps(list(data['age_data'].keys())),
        'age_data_json': json.dumps(list(data['age_data'].values())),
        
        'news_data_json': json.dumps(list(data['newsletter_data'].values())),
        
        'zone_labels_json': json.dumps(list(data['zone_data'].keys())),
        'zone_data_json': json.dumps(list(data['zone_data'].values())),
        
        'type_labels_json': json.dumps(list(data['type_data'].keys())),
        'type_data_json': json.dumps(list(data['type_data'].values())),
        
        'channel_data_json': json.dumps(list(data['channel_data'].values())),
        
        'maint_zone_data_json': json.dumps(list(data['maint_zone_data'].values())),
    }
    return render(request, 'core/reports.html', context)

def generate_report_pdf(request):
    if request.method == 'POST':
        # Pobieramy parametry z formularza
        period_type = request.POST.get('period_type', 'month')
        date_ref = request.POST.get('date_ref')
        sections = request.POST.getlist('report_sections') # Lista checkboxów
        
        data = get_report_data(period_type, date_ref)
        
        # Kontekst dla PDF
        context = {
            'data': data,
            'sections': sections,
            'generated_at': datetime.now(),
            'generated_by': request.user
        }
        
        # Renderowanie szablonu HTML dla PDF
        template = get_template('core/report_pdf.html')
        html = template.render(context)
        
        # Generowanie pliku PDF
        response = HttpResponse(content_type='application/pdf')
        response['Content-Disposition'] = f'attachment; filename="Raport_{data["period_label"]}.pdf"'
        
        pisa_status = pisa.CreatePDF(html, dest=response)
        
        if pisa_status.err:
            return HttpResponse('Błąd generowania PDF', status=500)
        return response
    
    return redirect('reports')

def add_maintenance(request):
    if not request.session.get('user_id'): return redirect('login_user')
    if request.method == 'POST':
        # ... (logika dodawania maintenance) ...
        pass
    return redirect('home')

def add_promotion(request):
    if not request.session.get('user_id'): return redirect('login_user')
    if request.method == 'POST':
        # ... (logika dodawania promocji) ...
        pass
    return redirect('home')

# ----------------------------------------------------------------------
# NOWE WIDOKI AKTUALNOŚCI (NEWS) - TO CZEGO BRAKOWAŁO
# ----------------------------------------------------------------------

def news_list(request):
    # Pobieramy wszystkie newsy, najnowsze na górze
    news_qs = NewsArticle.objects.all().order_by('-created_at')
    
    # Konfiguracja paginacji: 6 newsów na stronę
    paginator = Paginator(news_qs, 6) 
    
    page = request.GET.get('page')
    try:
        news_page = paginator.page(page)
    except PageNotAnInteger:
        # Jeśli page nie jest intem (np. puste), pobierz pierwszą
        news_page = paginator.page(1)
    except EmptyPage:
        # Jeśli page poza zakresem, pobierz ostatnią
        news_page = paginator.page(paginator.num_pages)

    # Context processor global_promo załatwia pasek, więc nie musimy go tu dodawać ręcznie
    # jeśli zaimplementowałeś to w base.html. Jeśli nie, zostaw jak jest.
    
    context = {
        'page_title': 'Aktualności',
        'news_page': news_page, # Przekazujemy obiekt strony, nie całą listę
    }
    return render(request, 'core/news/list.html', context)

def news_detail(request, article_id):
    """Widok pojedynczego artykułu"""
    article = get_object_or_404(NewsArticle, pk=article_id)
    
    user_id = request.session.get('user_id')
    logged_in_user = None
    if user_id: 
        try: logged_in_user = AppUser.objects.get(pk=user_id)
        except: pass

    context = {
        'page_title': article.title,
        'article': article,
        'logged_in_user': logged_in_user
    }
    return render(request, 'core/news/detail.html', context)

def add_news(request):
    """Panel dodawania artykułu"""
    user_id = request.session.get('user_id')
    if not user_id: return redirect('login_user')
    
    logged_in_user = get_object_or_404(AppUser, pk=user_id)
    
    if logged_in_user.role == 'client':
        messages.error(request, "Brak uprawnień.")
        return redirect('home')

    if request.method == 'POST':
        form = NewsArticleForm(request.POST, request.FILES)
        if form.is_valid():
            article = form.save(commit=False)
            article.author = logged_in_user
            article.save()
            messages.success(request, "Opublikowano artykuł!")
            return redirect('home')
    else:
        form = NewsArticleForm()

    context = {
        'page_title': 'Napisz Artykuł',
        'form': form,
        'user': logged_in_user
    }
    return render(request, 'core/news/add.html', context)

# ----------------------------------------------------------------------
# WYSZUKIWANIE WEKTOROWE
# ----------------------------------------------------------------------

def search_view(request):
    """
    Widok obsługujący wyszukiwarkę AI.
    """
    user_id = request.session.get('user_id')
    logged_in_user = None
    if user_id:
        try: logged_in_user = AppUser.objects.get(pk=user_id)
        except: pass

    query = request.GET.get('q', '')
    results = []
    
    if query:
        # Wywołujemy nasz serwis AI
        results = perform_vector_search(query)

    context = {
        'page_title': 'Wyszukiwarka',
        'logged_in_user': logged_in_user,
        'query': query,
        'results': results
    }
    return render(request, 'core/search.html', context)

# ----------------------------------------------------------------------
# OFERTY PRACY (KARIERA)
# ----------------------------------------------------------------------

def jobs_list(request):
    """Lista ofert pracy"""
    user_id = request.session.get('user_id')
    logged_in_user = None
    if user_id: 
        try: logged_in_user = AppUser.objects.get(pk=user_id)
        except: pass

    offers = JobOffer.objects.filter(is_active=True)
    
    context = {
        'page_title': 'Oferty Pracy',
        'offers': offers,
        'logged_in_user': logged_in_user
    }
    return render(request, 'core/jobs/list.html', context)

def job_detail(request, job_id):
    """Szczegóły oferty"""
    user_id = request.session.get('user_id')
    logged_in_user = None
    if user_id: 
        try: logged_in_user = AppUser.objects.get(pk=user_id)
        except: pass

    offer = get_object_or_404(JobOffer, pk=job_id)

    context = {
        'page_title': offer.title,
        'offer': offer,
        'logged_in_user': logged_in_user
    }
    return render(request, 'core/jobs/detail.html', context)

def add_job(request):
    """Panel dodawania oferty (Admin/Pracownik)"""
    user_id = request.session.get('user_id')
    if not user_id: return redirect('login_user')
    
    logged_in_user = get_object_or_404(AppUser, pk=user_id)
    
    if logged_in_user.role == 'client':
        messages.error(request, "Brak uprawnień.")
        return redirect('home')

    if request.method == 'POST':
        form = JobOfferForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, "Dodano ofertę pracy!")
            return redirect('jobs_list')
    else:
        form = JobOfferForm()

    context = {
        'page_title': 'Dodaj Ofertę Pracy',
        'form': form,
        'user': logged_in_user
    }
    return render(request, 'core/jobs/add.html', context)

# ----------------------------------------------------------------------
# STRONY STATYCZNE
# ----------------------------------------------------------------------

def about_us(request):
    user_id = request.session.get('user_id')
    logged_in_user = None
    if user_id: 
        try: logged_in_user = AppUser.objects.get(pk=user_id)
        except: pass
        
    context = {
        'page_title': 'O Spółce',
        'logged_in_user': logged_in_user
    }
    return render(request, 'core/about.html', context)

def attractions(request):
    user_id = request.session.get('user_id')
    logged_in_user = None
    if user_id: 
        try: logged_in_user = AppUser.objects.get(pk=user_id)
        except: pass
        
    context = {
        'page_title': 'Nasze Atrakcje',
        'logged_in_user': logged_in_user
    }
    return render(request, 'core/attractions.html', context)

def faq(request):
    user_id = request.session.get('user_id')
    logged_in_user = None
    if user_id: 
        try: logged_in_user = AppUser.objects.get(pk=user_id)
        except: pass
        
    context = {
        'page_title': 'Pytania i Odpowiedzi (FAQ)',
        'logged_in_user': logged_in_user
    }
    return render(request, 'core/faq.html', context)

# ----------------------------------------------------------------------
# PANEL ZARZĄDZANIA (ADMIN DASHBOARD)
# ----------------------------------------------------------------------

@login_required
def management_panel(request):
    # 1. Weryfikacja uprawnień (Admin/Manager)
    if request.user.role not in ['admin', 'manager']:
        messages.error(request, "Brak uprawnień do panelu zarządzania.")
        return redirect('home')

    if ZoneCapacity.objects.count() == 0:
        ZoneCapacity.objects.create(zone='pool', capacity=150)
        ZoneCapacity.objects.create(zone='sauna', capacity=50)
        ZoneCapacity.objects.create(zone='spa', capacity=10)

    # 2. OBSŁUGA AKCJI POST (Formularze)
    if request.method == 'POST':
        action = request.POST.get('action')

        # --- A. Aktualizacja Limitów Stref ---
        if action == 'update_zones':
            try:
                zones = ZoneCapacity.objects.all()
                for z in zones:
                    # Pobieramy dane z inputów np. capacity_pool
                    new_cap = request.POST.get(f'capacity_{z.zone}')
                    if new_cap:
                        z.capacity = int(new_cap)
                        z.save()
                messages.success(request, "Zaktualizowano limity stref.")
            except ValueError:
                messages.error(request, "Błąd wartości liczbowej.")
            return redirect('management')

        # --- B. Dodawanie Promocji ---
        elif action == 'add_promo':
            try:
                # Jeśli kod nie podany, ustawiamy None (oznacza promocję automatyczną)
                raw_code = request.POST.get('code', '').strip()
                code = raw_code.upper() if raw_code else None
                
                Promotion.objects.create(
                    name=request.POST.get('name'),
                    code=code, 
                    discount_percentage=int(request.POST.get('discount')),
                    start_date=request.POST.get('start_date'),
                    end_date=request.POST.get('end_date'),
                    active=True
                )
                type_msg = "automatyczną" if not code else f"z kodem {code}"
                messages.success(request, f"Dodano promocję {type_msg}.")
            except Exception as e:
                messages.error(request, f"Błąd: {e}")
            return redirect('management')

        # --- C. Usuwanie Promocji ---
        elif action == 'delete_promo':
            pid = request.POST.get('promo_id')
            Promotion.objects.filter(id=pid).delete()
            messages.success(request, "Usunięto promocję.")
            return redirect('management')

        # --- D. Inne akcje (np. Reset hasła klienta) ---
        elif action == 'reset_password_client':
            cid = request.POST.get('client_id')
            client = AppUser.objects.filter(id=cid).first()
            if client:
                client.set_password('Aquapark123!') # Hasło tymczasowe
                client.save()
                messages.success(request, f"Zresetowano hasło dla {client.email}")
            return redirect('management')

    # 3. POBIERANIE DANYCH (GET)

    # --- Statystyki (Dashboard) ---
    today = timezone.now().date()
    tickets_today = Ticket.objects.filter(date=today).count()
    active_visitors = Ticket.objects.filter(status='inside').count()
    
    # --- Konfiguracja Obiektu ---
    zones_cap = ZoneCapacity.objects.all()
    today_hours = DailyOpeningHours.objects.filter(date=today).first()
    default_settings = FacilitySettings.objects.first()
    
    # --- Cennik ---
    prices = TicketPrice.objects.all().order_by('zone', 'duration')

    # --- Personel ---
    staff_list = AppUser.objects.filter(role__in=['admin', 'employee', 'manager']).order_by('-role', 'last_name')

    # --- Klienci (Wyszukiwarka) ---
    search_query = request.GET.get('query', '')
    clients_list = []
    if search_query:
        clients_list = AppUser.objects.filter(role='client').filter(
            Q(email__icontains=search_query) | 
            Q(last_name__icontains=search_query)
        )[:10]

    promotions = Promotion.objects.all().order_by('-active', 'end_date')

    # --- MAGAZYN ---
    inventory = InventoryItem.objects.all().order_by('quantity')
    low_stock_count = inventory.filter(quantity__lte=F('min_quantity')).count()
    
    # Ostatnie logi magazynowe (historia)
    inventory_logs = InventoryLog.objects.select_related('item', 'user').order_by('-created_at')[:10]

    maintenances = Maintenance.objects.filter(end_date__gte=today).order_by('start_date')

    context = {
        'page_title': 'Panel Zarządzania',
        'logged_in_user': request.user,
        'now': timezone.now(),
        'tickets_today': tickets_today,
        'active_visitors': active_visitors,
        'low_stock_count': low_stock_count,
        'zones_cap': zones_cap,
        'today_hours': today_hours,
        'default_settings': default_settings,
        'prices': prices,
        'staff_list': staff_list,
        'clients_list': clients_list,
        'search_query': search_query,
        'promotions': promotions,
        'inventory': inventory,
        'inventory_logs': inventory_logs, # Przekazujemy logi
        'maintenances': maintenances,
        'staff_form': StaffCreationForm(), 
    }

    return render(request, 'core/management.html', context)

# --- NOWA FUNKCJA DO OBSŁUGI MAGAZYNU (ADD/REMOVE) ---
@login_required
def manage_inventory_stock(request):
    if request.method == 'POST':
        item_id = request.POST.get('item_id')
        operation = request.POST.get('operation') # 'add' lub 'remove'
        amount_str = request.POST.get('amount')
        reason_select = request.POST.get('reason_select')
        reason_custom = request.POST.get('reason_custom')
        
        if not (item_id and amount_str and operation):
            messages.error(request, "Brak danych.")
            return redirect('management')

        try:
            item = InventoryItem.objects.get(pk=item_id)
            amount = Decimal(amount_str)
            
            # Ustalanie powodu
            final_reason = reason_custom if reason_custom else reason_select
            if not final_reason:
                final_reason = "Brak podanego powodu"

            if operation == 'add':
                item.quantity += amount
                msg = f"Dodano {amount} {item.unit} do {item.name}"
            elif operation == 'remove':
                if item.quantity < amount:
                    messages.error(request, f"Błąd: Stan magazynowy ({item.quantity}) jest mniejszy niż wydawana ilość.")
                    return redirect('management')
                item.quantity -= amount
                msg = f"Wydano {amount} {item.unit} z {item.name}"
            
            item.save()
            
            # Tworzenie logu
            InventoryLog.objects.create(
                item=item,
                user=request.user,
                action=operation,
                quantity_changed=amount,
                reason=final_reason
            )
            
            messages.success(request, msg)
            
        except Exception as e:
            messages.error(request, f"Błąd operacji: {e}")
            
    return redirect('management')

# --- AKCJE MODUŁU 1 (CENY, GODZINY, LIMITY) ---

def update_prices(request):
    if request.method == 'POST' and request.session.get('user_id'):
        # Prosta edycja: pobieramy ID i Price z formularza
        for key, value in request.POST.items():
            if key.startswith('price_'):
                p_id = key.split('_')[1]
                try:
                    p = TicketPrice.objects.get(pk=p_id)
                    p.price = float(value)
                    p.save()
                except: pass
        messages.success(request, "Cennik zaktualizowany.")
    return redirect('management')

def update_daily_hours(request):
    """
    Obsługuje zarówno zmianę godzin otwarcia całego obiektu,
    jak i zamykanie poszczególnych stref (tworząc Maintenance).
    """
    if request.method == 'POST':
        date_str = request.POST.get('date')
        if not date_str:
            messages.error(request, "Podaj datę.")
            return redirect('management')
            
        target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        reason = request.POST.get('reason', '')
        
        # Sprawdzamy, czy wybrano konkretne strefy do zamknięcia
        closed_zones = request.POST.getlist('closed_zones') # np. ['pool', 'sauna']
        is_global_closed = request.POST.get('is_closed') == 'on'
        
        # 1. Jeśli wybrano strefy - tworzymy Przerwy Techniczne (Maintenance)
        if closed_zones:
            created_count = 0
            for zone in closed_zones:
                # Sprawdź czy już nie ma takiej przerwy, żeby nie dublować
                exists = Maintenance.objects.filter(
                    zone=zone, start_date=target_date, end_date=target_date
                ).exists()
                
                if not exists:
                    Maintenance.objects.create(
                        zone=zone,
                        start_date=target_date,
                        end_date=target_date,
                        reason=reason or "Wyłączenie techniczne"
                    )
                    created_count += 1
            
            if created_count > 0:
                messages.success(request, f"Utworzono wyłączenia techniczne dla {created_count} stref w dniu {target_date}.")
            else:
                messages.info(request, "Wyłączenia dla tych stref w tym dniu już istnieją.")
        
        # 2. Aktualizacja godzin otwarcia (lub globalne zamknięcie)
        # Niezależnie od stref, możemy chcieć zmienić godziny dla reszty obiektu
        start_h = request.POST.get('start_hour')
        end_h = request.POST.get('end_hour')
        
        # Jeśli nie podano godzin, a nie zamykamy globalnie -> nie ruszamy DailyOpeningHours
        if start_h and end_h or is_global_closed:
            DailyOpeningHours.objects.update_or_create(
                date=target_date,
                defaults={
                    'start_hour': start_h if start_h else "08:00",
                    'end_hour': end_h if end_h else "22:00",
                    'is_closed': is_global_closed,
                    'reason': reason
                }
            )
            if is_global_closed:
                messages.warning(request, f"CAŁY OBIEKT ZAMKNIĘTY w dniu {target_date}.")
            else:
                messages.success(request, f"Zaktualizowano godziny ogólne w dniu {target_date}.")

    return redirect('management')

def update_capacity(request):
    if request.method == 'POST':
        zone = request.POST.get('zone')
        capacity = request.POST.get('capacity')
        reason = request.POST.get('reason')
        c_type = request.POST.get('change_type')
        
        if zone and capacity:
            zc, _ = ZoneCapacity.objects.get_or_create(zone=zone)
            zc.capacity = int(capacity)
            zc.last_change_reason = reason
            zc.change_type = c_type
            zc.save()
            messages.success(request, f"Zmieniono limit strefy {zone}.")
    return redirect('management')

# --- AKCJE MODUŁU 2 (PERSONEL, KLIENCI) ---

def create_staff(request):
    if request.method == 'POST':
        form = StaffCreationForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.password_plain = form.cleaned_data['password'] # Uproszczone hasło
            user.save()
            messages.success(request, "Utworzono konto pracownika.")
        else:
            messages.error(request, "Błąd tworzenia pracownika.")
    return redirect('management')

def manage_user(request, user_id):
    """Reset hasła lub usuwanie"""
    action = request.POST.get('action')
    target_user = get_object_or_404(AppUser, pk=user_id)
    
    if action == 'reset_password':
        new_pass = uuid.uuid4().hex[:8]
        target_user.password_plain = new_pass
        target_user.save()
        messages.success(request, f"Nowe hasło dla {target_user.email}: {new_pass}")
    
    elif action == 'delete':
        target_user.delete()
        messages.warning(request, "Użytkownik usunięty.")
        
    return redirect('management')

# --- AKCJE MODUŁU 5 (INVENTORY - Szybka edycja) ---
def update_inventory_quick(request):
    if request.method == 'POST':
        item_id = request.POST.get('item_id')
        new_qty = request.POST.get('quantity')
        if item_id and new_qty:
            item = get_object_or_404(InventoryItem, pk=item_id)
            item.quantity = new_qty
            item.save()
            messages.success(request, f"Zaktualizowano stan: {item.name}")
    return redirect('management')

# ----------------------------------------------------------------------
# BRAMKA / WALIDACJA BILETÓW
# ----------------------------------------------------------------------

def gate_check(request):
    user_id = request.session.get('user_id')
    if not user_id: return redirect('login_user')
    
    logged_in_user = get_object_or_404(AppUser, pk=user_id)
    
    # Dostęp tylko dla pracowników i adminów
    if logged_in_user.role == 'client':
        messages.error(request, "Brak uprawnień do bramki.")
        return redirect('home')

    result = None # Słownik z wynikiem operacji do wyświetlenia
    
    if request.method == 'POST':
        form = GateCheckForm(request.POST)
        if form.is_valid():
            code = form.cleaned_data['ticket_code'].strip().upper()
            
            try:
                ticket = Ticket.objects.get(ticket_code=code)
                # FIX: Używamy timezone.now() zamiast datetime.now() dla zgodności stref czasowych
                now = timezone.now()
                
                # --- SCENARIUSZ 1: WEJŚCIE (Bilet jest 'active') ---
                if ticket.status == 'active':
                    # 1. Sprawdzenie daty
                    if ticket.date != now.date():
                        result = {
                            'status': 'error',
                            'msg': f'BŁĄD DATY! Bilet ważny na: {ticket.date}',
                            'ticket': ticket
                        }
                    else:
                        ticket.status = 'inside'
                        ticket.actual_entry_time = now
                        ticket.save()
                        
                        result = {
                            'status': 'success_entry',
                            'msg': 'WEJŚCIE ZATWIERDZONE',
                            'time': now.strftime('%H:%M:%S'),
                            'ticket': ticket
                        }

                # --- SCENARIUSZ 2: WYJŚCIE (Bilet jest 'inside') ---
                elif ticket.status == 'inside':
                    ticket.status = 'completed'
                    ticket.actual_exit_time = now
                    ticket.save()
                    
                    # Obliczenie czasu pobytu
                    entry_dt = ticket.actual_entry_time
                    
                    # Różnica czasu (timedelta)
                    duration_delta = now - entry_dt
                    duration_minutes = int(duration_delta.total_seconds() / 60)
                    
                    # Limit z biletu (w minutach)
                    allowed_minutes = get_duration_minutes(ticket.duration)
                    
                    # Różnica: ujemna oznacza przekroczenie czasu
                    diff = allowed_minutes - duration_minutes
                    
                    msg_main = f"WYJŚCIE ZATWIERDZONE. Czas pobytu: {duration_minutes} min."
                    surcharge_info = ""
                    
                    if diff >= 0:
                        # Zmieścił się w czasie
                        result = {
                            'status': 'success_exit',
                            'msg': f"{msg_main} (W normie, zapas: {diff} min)",
                            'ticket': ticket
                        }
                    else:
                        # Przekroczenie czasu
                        overtime = abs(diff)
                        # Logika dopłaty: 1 zł za każdą minutę spóźnienia
                        # (Można dodać tu 10 min "czasu technicznego" na przebranie if overtime > 10)
                        
                        surcharge = overtime * 1.00 
                        surcharge_info = f"PRZEKROCZONO CZAS O {overtime} MIN! DO DOPŁATY: {surcharge:.2f} PLN"
                        
                        result = {
                            'status': 'warning_exit', # Styl ostrzegawczy (żółty/pomarańczowy)
                            'msg': msg_main,
                            'surcharge': surcharge_info,
                            'ticket': ticket
                        }

                # --- SCENARIUSZ 3: BILET NIEWAŻNY ---
                else:
                    status_pl = ticket.get_status_display()
                    result = {
                        'status': 'error',
                        'msg': f'ODMOWA WSTĘPU. Status biletu: {status_pl}',
                        'ticket': ticket
                    }

            except Ticket.DoesNotExist:
                result = {
                    'status': 'error',
                    'msg': 'KOD NIEISTNIEJE'
                }
            
            # Czyścimy formularz po skanie, żeby był gotowy na następny
            form = GateCheckForm()
    else:
        form = GateCheckForm()

    context = {
        'page_title': 'Bramka Kontrolna',
        'form': form,
        'result': result
    }
    return render(request, 'core/gate.html', context)

# ----------------------------------------------------------------------
# RESETOWANIE HASŁA
# ----------------------------------------------------------------------

def forgot_password(request):
    """Krok 1: Użytkownik podaje email, system wysyła link"""
    if request.method == 'POST':
        form = PasswordResetRequestForm(request.POST)
        if form.is_valid():
            email = form.cleaned_data['email']
            user = AppUser.objects.filter(email=email).first()
            
            if user:
                # 1. Usuwamy stare tokeny tego usera (żeby nie śmiecić)
                PasswordResetToken.objects.filter(user=user).delete()
                
                # 2. Tworzymy nowy token
                reset_token = PasswordResetToken.objects.create(user=user)
                
                # 3. Budujemy link (absolutny URL)
                # request.build_absolute_uri tworzy np. http://127.0.0.1:8000/reset-password/UUID/
                link = request.build_absolute_uri(reverse('reset_password_confirm', args=[reset_token.token]))
                
                # 4. Wysyłamy maila
                send_html_email(
                    subject="🔐 Aquapark: Resetowanie hasła",
                    template_name="password_reset_link.html",
                    context={'link': link, 'user': user},
                    recipient_list=[email]
                )
            
            # Ze względów bezpieczeństwa zawsze pokazujemy ten sam komunikat
            # (żeby nie zdradzać, czy email jest w bazie)
            messages.success(request, "Jeśli podany adres istnieje w bazie, wysłaliśmy na niego link do zmiany hasła.")
            return redirect('login_user')
    else:
        form = PasswordResetRequestForm()

    context = {
        'page_title': 'Zapomniałem hasła',
        'form': form
    }
    return render(request, 'core/forgot_password.html', context)


def reset_password_confirm(request, token):
    """Krok 2: Użytkownik klika w link i zmienia hasło"""
    
    # 1. Weryfikacja tokena
    try:
        reset_token = PasswordResetToken.objects.get(token=token)
    except PasswordResetToken.DoesNotExist:
        messages.error(request, "Link jest nieprawidłowy lub wygasł.")
        return redirect('login_user')

    # 2. Sprawdzenie ważności czasowej
    if not reset_token.is_valid():
        messages.error(request, "Link wygasł. Wygeneruj nowy.")
        reset_token.delete()
        return redirect('forgot_password')

    # 3. Obsługa formularza
    if request.method == 'POST':
        # Pobieramy dane bezpośrednio z inputów HTML
        new_pass = request.POST.get('new_password')
        confirm_pass = request.POST.get('confirm_password')

        # Walidacja A: Czy hasła są takie same?
        if new_pass != confirm_pass:
            messages.error(request, "Podane hasła nie są identyczne.")
            return render(request, 'reset_password_confirm.html')

        # Walidacja B: Jedyny wymóg - minimum 8 znaków
        if len(new_pass) < 8:
            messages.error(request, "Hasło musi mieć co najmniej 8 znaków.")
            return render(request, 'reset_password_confirm.html')

        # Zapis hasła
        user = reset_token.user
        user.set_password(new_pass) # Haszowanie (nie używaj password_plain!)
        user.save()
        
        # Usuwamy zużyty token
        reset_token.delete()
        
        messages.success(request, "Hasło zostało zmienione. Możesz się zalogować.")
        return redirect('login_user')

    # GET: Wyświetlenie pustego formularza
    return render(request, 'core/reset_password_confirm.html')
    
def delete_job(request, job_id):
    """Usuwanie oferty pracy (Tylko Admin/Manager)"""
    user_id = request.session.get('user_id')
    if not user_id: return redirect('login_user')
    
    logged_in_user = get_object_or_404(AppUser, pk=user_id)
    
    # Sprawdzenie uprawnień
    if logged_in_user.role not in ['admin', 'manager']:
        messages.error(request, "Brak uprawnień do usuwania ofert.")
        return redirect('jobs_list')

    if request.method == 'POST':
        offer = get_object_or_404(JobOffer, pk=job_id)
        title = offer.title
        offer.delete()
        messages.success(request, f"Usunięto ofertę pracy: {title}")
        return redirect('jobs_list')
    
    return redirect('jobs_list')
    
def delete_news(request, article_id):
    """Usuwanie aktualności (Tylko Admin/Manager)"""
    user_id = request.session.get('user_id')
    if not user_id: return redirect('login_user')
    
    logged_in_user = get_object_or_404(AppUser, pk=user_id)
    
    # Sprawdzenie uprawnień
    if logged_in_user.role not in ['admin', 'manager']:
        messages.error(request, "Brak uprawnień do usuwania aktualności.")
        return redirect('news_list')

    if request.method == 'POST':
        article = get_object_or_404(NewsArticle, pk=article_id)
        title = article.title
        article.delete()
        messages.success(request, f"Usunięto artykuł: {title}")
        return redirect('news_list')
    
    return redirect('news_list')