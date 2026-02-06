# core/views.py
import os
import json  # <--- TO NAPRAWIA BŁĄD Z KONSOLI
from django.conf import settings
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.core.validators import validate_email
from django.core.exceptions import ValidationError
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string
from email.mime.image import MIMEImage
from django.http import HttpResponse # <-- DODAJ
from .models import AppUser
from datetime import date, timedelta # <-- Dodaj timedelta do importów daty
from django.db.models import Count # <-- WAŻNY IMPORT DO LICZENIA
from django.contrib import messages # <-- KONIECZNY IMPORT DO KOMUNIKATÓW
from .models import Ticket # <-- Importujemy nowy model
from .models import Maintenance # <-- Importujemy nowy model
from .models import Holiday, TicketPrice, NewsletterSubscriber, Promotion # <-- Dodano nowe modele
from datetime import date, datetime
import uuid # Do generowania losowych haseł/maili dla kont tymczasowych
from django.db.models import Q # Do wyszukiwania OR (email lub telefon)
from django.http import FileResponse # <-- WAŻNY IMPORT
# Dodaj import narzędzi z utils
from .utils import generate_unique_ticket_code, generate_pdf_for_tickets, send_html_email

# ----------------------------------------------------------------------
# NOWY WIDOK ZMIANY HASŁA
# ----------------------------------------------------------------------

def change_password(request):
    # Wymagane zalogowanie
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect(reverse('login_user'))
    
    logged_in_user = get_object_or_404(AppUser, pk=user_id)
    success_message = None
    error_message = None
    
    if request.method == 'POST':
        # Nowe hasło i jego potwierdzenie
        new_password = request.POST.get('new_password')
        confirm_password = request.POST.get('confirm_password')
        
        # 1. Walidacja
        if new_password != confirm_password:
            error_message = "Podane hasła nie są identyczne."
        elif len(new_password) != 8:
            # Pamiętamy, że nasze hasła mają mieć dokładnie 8 znaków
            error_message = "Nowe hasło musi mieć dokładnie 8 znaków."
        else:
            old_pass = logged_in_user.password_plain
            logged_in_user.password_plain = new_pass
            logged_in_user.save()
            success_message = "Hasło zmienione."
            
            # --> WYSYŁKA EMAIL
            send_html_email(
                subject="🔐 Aquapark: Zmiana hasła",
                template_name="password_changed.html",
                context={'old_password': old_pass, 'new_password': new_pass},
                recipient_list=[logged_in_user.email]
            )
            msg.attach_alternative(html_content, "text/html")
            
            try:
                msg.send(fail_silently=False)
            except Exception as e:
                print(f"BŁĄD WYSYŁKI E-MAILA O ZMIANIE HASŁA: {e}")
            
    context = {
        'page_title': 'Zmiana Hasła',
        'user': logged_in_user,
        'success_message': success_message,
        'error_message': error_message,
    }
    return render(request, 'core/change_password.html', context)

# ----------------------------------------------------------------------
# NOWE WIDOKI LOGOWANIA I WYLOWANANIA
# ----------------------------------------------------------------------

def login_user(request):
    error_message = None
    
    if request.method == 'POST':
        email = request.POST.get('email')
        password = request.POST.get('password')
        
        try:
            # 1. Sprawdź, czy użytkownik istnieje
            user = AppUser.objects.get(email=email)
            
            # 2. Sprawdź hasło
            # UWAGA: W prostym systemie hasła są jawne (password_plain). 
            # W produkcyjnym systemie użyjemy haszowania i Django Auth.
            if user.password_plain == password:
                # 3. Utrzymanie sesji
                # Używamy standardowego mechanizmu sesji Django do zapisania ID zalogowanego użytkownika
                request.session['user_id'] = user.id
                request.session['user_email'] = user.email # Opcjonalnie zapisz email dla łatwego wyświetlania
                
                return redirect(reverse('home')) # Przekieruj na stronę główną
            else:
                error_message = "Niepoprawne hasło."
                
        except AppUser.DoesNotExist:
            error_message = "Konto o podanym adresie e-mail nie istnieje."
        
    context = {
        'page_title': 'Logowanie Użytkownika',
        'error_message': error_message
    }
    return render(request, 'core/login.html', context)


def logout_user(request):
    # Usunięcie danych sesji
    if 'user_id' in request.session:
        del request.session['user_id']
    if 'user_email' in request.session:
        del request.session['user_email']
    
    # Lub użycie request.session.flush() do usunięcia wszystkich kluczy
    
    return redirect(reverse('home')) # Przekieruj na stronę główną


# Modyfikacja widoku home
def home(request):
    # Pobierz dane z sesji
    user_id = request.session.get('user_id')
    logged_in_user = None
    
    if user_id:
        try:
            logged_in_user = AppUser.objects.get(pk=user_id)
        except AppUser.DoesNotExist:
            # Jeśli ID jest w sesji, ale rekord nie istnieje (np. po usunięciu konta), wyczyść sesję
            if 'user_id' in request.session:
                del request.session['user_id']
    
    # Pobierz wszystkich użytkowników do wyświetlenia tabeli
    users = AppUser.objects.all()

    # Pobieramy przyszłe lub trwające prace serwisowe
    maintenances = Maintenance.objects.filter(end_date__gte=date.today()).order_by('start_date')

    # Pobieramy aktywne promocje do wyświetlenia w tabeli
    promotions = Promotion.objects.all().order_by('-active', 'end_date')
    
    context = {
        'page_title': 'Strona Główna',
        'users': users,
        'logged_in_user': logged_in_user, # Dodajemy informację o zalogowanym użytkowniku
        'maintenances': maintenances, # <-- Przekazujemy do szablonu
        'promotions': promotions, # <-- Przekazujemy listę
    }
    return render(request, 'core/home.html', context)

# ----------------------------------------------------------------------
# 2. NOWY WIDOK: DODAWANIE PROMOCJI
# ----------------------------------------------------------------------
def add_promotion(request):
    if not request.session.get('user_id'):
        return redirect('login_user')

    if request.method == 'POST':
        name = request.POST.get('name')
        code = request.POST.get('code') # Może być puste
        discount = request.POST.get('discount')
        zone = request.POST.get('zone')
        start_date = request.POST.get('start_date')
        end_date = request.POST.get('end_date')

        if name and discount and zone and start_date and end_date:
            try:
                disc_val = int(discount)
                if disc_val < 1 or disc_val > 100:
                    messages.error(request, "Zniżka musi być między 1 a 100%.")
                elif end_date < start_date:
                    messages.error(request, "Data końcowa wcześniejsza niż początkowa.")
                else:
                    Promotion.objects.create(
                        name=name,
                        code=code if code else None, # Zapisz None jeśli pusty string
                        discount_percentage=disc_val,
                        zone=zone,
                        start_date=start_date,
                        end_date=end_date
                    )
                    messages.success(request, "Dodano nową promocję/kod.")
            except ValueError:
                messages.error(request, "Błędna wartość zniżki.")
        else:
            messages.error(request, "Wypełnij wymagane pola.")

    return redirect('home')

# WIDOK REJESTRACJI
def register(request):
    error_message = None

    if request.method == 'POST':
	# Nowe pola
        first_name = request.POST.get('first_name') # <-- NOWE
        last_name = request.POST.get('last_name')   # <-- NOWE
        phone_number = request.POST.get('phone_number') # <-- NOWE

        email = request.POST.get('email')
        password = request.POST.get('password')

        # Pobieramy stan checkboxa (jeśli zaznaczony, zwróci 'on', jeśli nie - None)
        newsletter_consent = request.POST.get('newsletter_consent')

        # Walidacja e‑maila
        try:
            validate_email(email)
            if AppUser.objects.filter(email=email).exists():
                error_message = "Ten adres e-mail jest już zarejestrowany."
        except ValidationError:
            error_message = "Niepoprawny format adresu e-mail."

        # Walidacja długości hasła
        if not error_message and len(password) != 8:
            error_message = "Hasło musi mieć dokładnie 8 znaków."

        # Jeśli nie ma błędów – zapis do bazy i wysyłka maila
        if not error_message:
            AppUser.objects.create(
                email=email,
                password_plain=password,
                # Zapisujemy nowe pola
                first_name=first_name, 
                last_name=last_name,
                phone_number=phone_number
            )

            # Obsługa Newslettera
            if newsletter_consent == 'on':
                # Używamy get_or_create na wypadek, gdyby ten mail był już w bazie jako "gość"
                subscriber, created = NewsletterSubscriber.objects.get_or_create(email=email)
                # Aktualizujemy powiązanie z użytkownikiem
                subscriber.user = new_user
                subscriber.save()

            # --- PROTOKÓŁ WYSYŁKI E-MAILA Z OSADZONYM LOGO ---
            LOGO_CID = 'aquapark_logo'  # Unikalny ID dla logo

            context = {
                'email': email,
                'password': password,
                'site_name': 'Aquapark System',
                'logo_cid': LOGO_CID,
            }

            # --> WYSYŁKA EMAIL
            send_html_email(
                subject="🏊 Witaj w Aquaparku! Potwierdzenie konta",
                template_name="account_created.html",
                context={'email': email, 'password': password}, # Jawne hasło na prośbę
                recipient_list=[email]
            )

            return redirect(reverse('home'))

    # GET – wyświetlenie formularza
    context = {
        'page_title': 'Rejestracja Użytkownika',
        'error_message': error_message
    }
    return render(request, 'core/register.html', context)

# WIDOK USUWANIA UŻYTKOWNIKA
def delete_user(request, user_id):
    # 1. Pobierz dane użytkownika PRZED usunięciem
    user_to_delete = get_object_or_404(AppUser, pk=user_id)
    recipient_email = user_to_delete.email # Zapamiętaj adres e-mail
    
    # --> WYSYŁKA EMAIL (Przed usunięciem z bazy, póki mamy email)
    send_html_email(
        subject="🗑️ Aquapark: Usunięcie konta",
        template_name="account_deleted.html",
        context={},
        recipient_list=[email_addr]
    )   

    # 2. Usuń użytkownika
    user_to_delete.delete()
        
    # 4. Przekieruj z powrotem na stronę główną
    return redirect(reverse('home'))

def user_profile(request):
    # Wymagane zalogowanie: Sprawdź sesję
    user_id = request.session.get('user_id')
    if not user_id:
        # Przekieruj na stronę logowania, jeśli użytkownik nie jest zalogowany
        return redirect(reverse('login_user'))
    
    logged_in_user = get_object_or_404(AppUser, pk=user_id)
    success_message = None
    error_message = None
    
    if request.method == 'POST':
        # Dane z formularza POST
        new_first_name = request.POST.get('first_name')
        new_last_name = request.POST.get('last_name')
        new_phone_number = request.POST.get('phone_number')
        new_password = request.POST.get('password_plain') # Hasło jawne jest wyświetlane, ale edycja odbywa się oddzielnie
        newsletter_consent = request.POST.get('newsletter_consent') # 'on' lub None
        is_subscribed = NewsletterSubscriber.objects.filter(email=logged_in_user.email).exists()

        if newsletter_consent == 'on' and not is_subscribed:
            # Użytkownik chce się zapisać, a nie był
            NewsletterSubscriber.objects.create(email=logged_in_user.email, user=logged_in_user)
            # Jeśli wcześniej ustawiłeś success_message, dopisz do niego
            msg = "Zapisano do newslettera."
            success_message = f"{success_message} {msg}" if success_message else msg

        elif newsletter_consent is None and is_subscribed:
            # Użytkownik odznaczył checkboxa, a był zapisany -> Wypisujemy
            NewsletterSubscriber.objects.filter(email=logged_in_user.email).delete()
            msg = "Wypisano z newslettera."
            success_message = f"{success_message} {msg}" if success_message else msg

        changes = {}
        data_changed = False
        
        # 1. Porównanie i rejestrowanie zmian
        
        # Imię
        if logged_in_user.first_name != new_first_name:
            changes['Imię'] = {'old': logged_in_user.first_name, 'new': new_first_name}
            logged_in_user.first_name = new_first_name
            data_changed = True
            
        # Nazwisko
        if logged_in_user.last_name != new_last_name:
            changes['Nazwisko'] = {'old': logged_in_user.last_name, 'new': new_last_name}
            logged_in_user.last_name = new_last_name
            data_changed = True
            
        # Numer Telefonu
        if logged_in_user.phone_number != new_phone_number:
            changes['Numer Telefonu'] = {'old': logged_in_user.phone_number, 'new': new_phone_number}
            logged_in_user.phone_number = new_phone_number
            data_changed = True

        # UWAGA: Hasło jest obsługiwane przez osobny mechanizm zgodnie z prośbą,
        # więc nie edytujemy go tutaj, nawet jeśli jest w formularzu (co w tym przypadku usunęliśmy z formularza,
        # by uniknąć pomyłek, patrz Krok 3).

        # 2. Zapis zmian i wysyłka powiadomienia
        if data_changed:
            logged_in_user.save()
            success_message = "Dane zostały pomyślnie zaktualizowane!"
            
            # --- Wysyłka e-maila o zmianie danych ---
            
            context = {
                'email': logged_in_user.email,
                'changes': changes, # Przekazujemy tylko pola, które się zmieniły
            }
            html_content = render_to_string('email_templates/data_changed.html', context)
            text_content = f"Witaj {logged_in_user.email}, Twoje dane uległy zmianie. Szczegóły: {changes}"
            
            msg = EmailMultiAlternatives(
                subject='🚨 Ważne: Zmiana danych konta',
                body=text_content,
                from_email=settings.DEFAULT_FROM_EMAIL,
                to=[logged_in_user.email],
            )
            msg.attach_alternative(html_content, "text/html")
            
            # Możesz tutaj dodać kod osadzania logo (MIMEImage i Content-ID), 
            # jeśli chcesz, aby mail z powiadomieniem też je miał.
            
            try:
                msg.send(fail_silently=False)
            except Exception as e:
                print(f"BŁĄD WYSYŁKI E-MAILA O ZMIANIE DANYCH: {e}")
            
        else:
            error_message = "Nie wprowadzono żadnych zmian w formularzu."

    context = {
        'page_title': 'Panel Użytkownika',
        'user': logged_in_user,
        'is_subscribed': is_subscribed_now, # <-- PRZEKAZUJEMY STAN DO SZABLONU
        # ... (reszta zmiennych context: tickets, gender_choices itp.) ...
        'tickets': Ticket.objects.filter(user=logged_in_user).order_by('-date'), # upewnij się że masz to z poprzednich kroków
        'gender_choices': AppUser.GENDER_CHOICES,
        'age_choices': AppUser.AGE_CHOICES,
        'success_message': success_message,
        'error_message': error_message
    }
    return render(request, 'core/user_profile.html', context)

# ----------------------------------------------------------------------
# POPRAWIONY BUY_TICKETS
# ----------------------------------------------------------------------
def buy_tickets(request):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect(reverse('login_user'))
    
    logged_in_user = get_object_or_404(AppUser, pk=user_id)

    # 1. Serwisy
    active_maintenances = Maintenance.objects.filter(end_date__gte=date.today())
    maintenances_data = []
    for m in active_maintenances:
        maintenances_data.append({
            'start': m.start_date.strftime('%Y-%m-%d'),
            'end': m.end_date.strftime('%Y-%m-%d'),
            'zone': m.zone
        })

    # 2. Święta
    holidays_qs = Holiday.objects.values_list('date', flat=True)
    holidays_list = [h.strftime('%Y-%m-%d') for h in holidays_qs]

    # 3. Cennik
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

    # 4. PROMOCJE (Tu mógł być błąd)
    # Pobieramy wszystkie aktywne promocje
    active_promos_qs = Promotion.objects.filter(active=True)
    promos_data = []
    for p in active_promos_qs:
        promos_data.append({
            'name': p.name,
            'code': p.code if p.code else None, # Ważne: puste stringi zamieniamy na None
            'discount': p.discount_percentage,
            'zone': p.zone,
            'start': p.start_date.strftime('%Y-%m-%d'),
            'end': p.end_date.strftime('%Y-%m-%d')
        })

    # Obsługa POST (Zakup)
    if request.method == 'POST':
        tickets_json = request.POST.get('tickets_data')
        if tickets_json:
            try:
                tickets_list = json.loads(tickets_json)
                created_count = 0
                for item in tickets_list:
                    # Tutaj generowanie kodu jest automatyczne w modelu (save), więc nie musimy podawać ticket_code
                    Ticket.objects.create(
                        user=logged_in_user,
                        date=item['date'],
                        duration=item['duration'],
                        zone=item['zone'],
                        ticket_type=item['type'],
                        price=item['price'],
                        status='active'
                    )
                    created_count += 1
                messages.success(request, f'Sukces! Zakupiono {created_count} bilet(ów).')
                return redirect(reverse('user_profile'))
            except Exception as e:
                print(f"BŁĄD: {e}")
                messages.error(request, "Wystąpił błąd.")

    context = {
        'page_title': 'Kup Bilety',
        'user': logged_in_user,
        'maintenances_json': json.dumps(maintenances_data),
        'holidays_json': json.dumps(holidays_list),
        'prices_json': json.dumps(prices_data),
        'promos_json': json.dumps(promos_data), # <--- KLUCZOWE
    }

    # Generujemy PDF dla wszystkich kupionych biletów
                pdf_buffer = generate_pdf_for_tickets(created_tickets)
                
                # --> WYSYŁKA EMAIL Z ZAŁĄCZNIKIEM
                send_html_email(
                    subject="🎟️ Twoje bilety do Aquaparku",
                    template_name="ticket_purchase.html",
                    context={},
                    recipient_list=[logged_in_user.email],
                    attachment=pdf_buffer,
                    attachment_name="bilety_aquapark.pdf"
                )

                messages.success(request, f'Sukces! Zakupiono {created_count} bilet(ów).')
                return redirect(reverse('user_profile'))


def cancel_ticket(request, ticket_id):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect(reverse('login_user'))
    
    # Pobierz bilet i upewnij się, że należy do zalogowanego użytkownika
    ticket = get_object_or_404(Ticket, pk=ticket_id, user_id=user_id)
    
    # Anulować można tylko bilety aktywne
    if ticket.status == 'active':
        ticket.status = 'cancelled'
        ticket.save()

    # --> WYSYŁKA EMAIL
        send_html_email(
            subject="🛑 Aquapark: Anulowanie biletu",
            template_name="ticket_cancel.html",
            context={'ticket_code': ticket.ticket_code},
            recipient_list=[ticket.user.email]
        )
        
        messages.success(request, "Bilet został anulowany.")

    return redirect(reverse('user_profile'))


# ----------------------------------------------------------------------
# AKTUALIZACJA WIDOKU PROFILU
# ----------------------------------------------------------------------

def user_profile(request):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect(reverse('login_user'))
    
    logged_in_user = get_object_or_404(AppUser, pk=user_id)
    success_message = None
    error_message = None
    
    # Obsługa edycji danych
    if request.method == 'POST':
        new_first_name = request.POST.get('first_name')
        new_last_name = request.POST.get('last_name')
        new_phone_number = request.POST.get('phone_number')
        
        # Nowe pola z formularza
        new_gender = request.POST.get('gender')
        new_age_group = request.POST.get('age_group')
        
        changes = {}
        data_changed = False
        
        # Porównywanie podstawowych danych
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

        # Porównywanie Płci (obsługa None/pustych stringów)
        # new_gender or None zamienia pusty string na None, co ułatwia porównanie
        current_gender = logged_in_user.gender if logged_in_user.gender else ""
        input_gender = new_gender if new_gender else ""
        
        if current_gender != input_gender:
            # Pobieramy czytelną nazwę dla maila (np. "Mężczyzna" zamiast "M")
            old_display = logged_in_user.get_gender_display() if logged_in_user.gender else "Brak"
            # Musimy znaleźć display dla nowej wartości
            new_display = dict(AppUser.GENDER_CHOICES).get(input_gender, "Brak")
            
            changes['Płeć'] = {'old': old_display, 'new': new_display}
            logged_in_user.gender = input_gender if input_gender else None
            data_changed = True

        # Porównywanie Wieku
        current_age = logged_in_user.age_group if logged_in_user.age_group else ""
        input_age = new_age_group if new_age_group else ""

        if current_age != input_age:
            old_display = logged_in_user.get_age_group_display() if logged_in_user.age_group else "Brak"
            new_display = dict(AppUser.AGE_CHOICES).get(input_age, "Brak")
            
            changes['Wiek'] = {'old': old_display, 'new': new_display}
            logged_in_user.age_group = input_age if input_age else None
            data_changed = True
            
        if data_changed: 
                logged_in_user.save()
            success_message = "Dane zaktualizowane."
            
            # --> WYSYŁKA EMAIL
            if changes: # Wysyłamy tylko jeśli są zmiany w słowniku changes
                send_html_email(
                    subject="📝 Aquapark: Zmiana danych osobowych",
                    template_name="data_changed.html",
                    context={'changes': changes},
                    recipient_list=[logged_in_user.email]
                )

        else:
            error_message = "Brak zmian."

    # Obsługa biletów
    Ticket.objects.filter(user=logged_in_user, status='active', date__lt=date.today()).update(status='archived')
    tickets = Ticket.objects.filter(user=logged_in_user).order_by('-date', '-purchase_date')

    context = {
        'page_title': 'Panel Użytkownika',
        'user': logged_in_user,
        'tickets': tickets,
        'success_message': success_message,
        'error_message': error_message,
        # PRZEKAZUJEMY OPCJE WYBORU DO SZABLONU
        'gender_choices': AppUser.GENDER_CHOICES,
        'age_choices': AppUser.AGE_CHOICES,
    }
    return render(request, 'core/user_profile.html', context)


    # 2. NOWY WIDOK DODAWANIA PRAC SERWISOWYCH
def add_maintenance(request):
    # Prosta ochrona - tylko zalogowani (w domyśle admini)
    if not request.session.get('user_id'):
        return redirect('login_user')

    if request.method == 'POST':
        start_date = request.POST.get('start_date')
        end_date = request.POST.get('end_date')
        zone = request.POST.get('zone')
        description = request.POST.get('description')

        if start_date and end_date and zone:
            # Walidacja dat
            if end_date < start_date:
                messages.error(request, "Data końcowa nie może być wcześniejsza niż początkowa.")
            else:
                Maintenance.objects.create(
                    start_date=start_date,
                    end_date=end_date,
                    zone=zone,
                    description=description
                )
                messages.success(request, "Dodano prace serwisowe.")
        else:
            messages.error(request, "Wypełnij wszystkie wymagane pola.")
            
    return redirect('home')

# ----------------------------------------------------------------------
# POPRAWIONY POS_PANEL
# ----------------------------------------------------------------------
def pos_panel(request):
    if not request.session.get('user_id'):
        return redirect('login_user')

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
        
    # PROMOCJE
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

    # Obsługa sprzedaży (POST)
    if request.method == 'POST':
        identifier = request.POST.get('client_identifier') # Email lub Telefon
        tickets_json = request.POST.get('tickets_data')
        
        # NOWOŚĆ: Promocje dla POS
        active_promos_qs = Promotion.objects.filter(active=True, end_date__gte=date.today())
        promos_data = []
        for p in active_promos_qs:
            promos_data.append({
                'name': p.name,
                'code': p.code,
                'discount': p.discount_percentage,
                'zone': p.zone,
                'start': p.start_date.strftime('%Y-%m-%d'),
                'end': p.end_date.strftime('%Y-%m-%d')
            })

        if identifier and tickets_json:
            try:
                # KROK 1: Znajdź lub stwórz użytkownika
                client_user = None
                
                # Sprawdzamy czy to wygląda na email (@)
                if '@' in identifier:
                    client_user = AppUser.objects.filter(email=identifier).first()
                else:
                    # Szukamy po numerze telefonu
                    client_user = AppUser.objects.filter(phone_number=identifier).first()
                
                # Jeśli nie znaleziono - tworzymy konto "tymczasowe/cieniowe"
                if not client_user:
                    # Generujemy losowe hasło, bo klient i tak go nie zna
                    random_password = str(uuid.uuid4())[:8]
                    
                    if '@' in identifier:
                        # Podano email - super, tworzymy konto na ten email
                        client_user = AppUser.objects.create(
                            email=identifier,
                            password_plain=random_password,
                            first_name="Klient",
                            last_name="Kasy"
                        )
                    else:
                        # Podano telefon - musimy wygenerować unikalny fake-email, 
                        # bo pole email w bazie jest wymagane i unikalne.
                        # Format: telefon@pos.placeholder
                        fake_email = f"{identifier}@pos.aquapark.local"
                        client_user = AppUser.objects.create(
                            email=fake_email,
                            phone_number=identifier,
                            password_plain=random_password,
                            first_name="Klient",
                            last_name="Telefon"
                        )

                # KROK 2: Parsowanie i zapis biletów
                tickets_list = json.loads(tickets_json)
                created_tickets_objects = [] # Lista obiektów do wydruku
                created_count = 0
                today = date.today()
                
                for item in tickets_list:
                    # item ma: zone, duration, type, price, quantity
                    quantity = int(item.get('quantity', 1))
                    
                    for _ in range(quantity):
                        Ticket.objects.create(
                            user=client_user,
                            date=today, # Data zawsze dzisiejsza
                            duration=item['duration'],
                            zone=item['zone'],
                            ticket_type=item['type'],
                            price=item['price'],
                            status='active', # Od razu aktywny (opłacony)
                            ticket_code=generate_unique_ticket_code() # <-- GENEROWANIE KODU
                        )
                        created_count += 1
                
                # --- OBSŁUGA DRUKOWANIA ---
                if need_print == 'on':
                    # Generujemy PDF
                    pdf_buffer = generate_pdf_for_tickets(created_tickets_objects)
                    
                    # Zwracamy plik PDF jako odpowiedź (przeglądarka pobierze go zamiast przeładować stronę)
                    # Uwaga: przy FileResponse messages.success mogą się nie wyświetlić, bo nie ma redirectu
                    response = FileResponse(pdf_buffer, as_attachment=True, filename=f'bilety_{identifier}.pdf')
                    return response
                
                messages.success(request, f'Sprzedano {created_count} biletów dla klienta: {identifier}.')
                return redirect('pos_panel') # Przeładuj czystą stronę

            except Exception as e:
                print(f"BŁĄD POS: {e}")
                messages.error(request, "Wystąpił błąd podczas finalizacji transakcji.")
        else:
            messages.error(request, "Brak danych klienta lub pusty koszyk.")

    context = {
        'page_title': 'Panel Kasjera (POS)',
        'holidays_json': json.dumps(holidays_list),
        'prices_json': json.dumps(prices_data),
        'promos_json': json.dumps(promos_data), # <--- KLUCZOWE
        'today_date': date.today().strftime('%Y-%m-%d')
    }
    return render(request, 'core/pos_panel.html', context)


def reports_dashboard(request):
    # Sprawdzamy stan logowania tylko po to, by wyświetlić "Wyloguj" w menu
    user_id = request.session.get('user_id')
    logged_in_user = None
    if user_id:
        try:
            logged_in_user = AppUser.objects.get(pk=user_id)
        except AppUser.DoesNotExist:
            pass

    # --- 1. PŁEĆ UŻYTKOWNIKÓW (Wykres Kołowy) ---
    # Pobieramy dane z bazy: [{'gender': 'M', 'count': 5}, {'gender': 'F', 'count': 3}, ...]
    gender_stats = AppUser.objects.values('gender').annotate(total=Count('gender'))
    
    gender_labels = []
    gender_data = []
    
    # Mapowanie kodów ('M', 'F') na pełne nazwy
    gender_dict = dict(AppUser.GENDER_CHOICES) 
    
    for item in gender_stats:
        code = item['gender']
        count = item['total']
        # Jeśli płeć nieustawiona (None), nazwijmy to 'Nie podano'
        label = gender_dict.get(code, 'Nie podano') if code else 'Nie podano'
        gender_labels.append(label)
        gender_data.append(count)

    # --- 2. WIEK UŻYTKOWNIKÓW (Wykres Kołowy) ---
    age_stats = AppUser.objects.values('age_group').annotate(total=Count('age_group'))
    age_labels = []
    age_data = []
    age_dict = dict(AppUser.AGE_CHOICES)

    for item in age_stats:
        code = item['age_group']
        count = item['total']
        label = age_dict.get(code, 'Nie podano') if code else 'Nie podano'
        age_labels.append(label)
        age_data.append(count)

    # --- 3. BILETY WG STREFY (Liczba + Wykres Słupkowy) ---
    ticket_zone_stats = Ticket.objects.values('zone').annotate(total=Count('id'))
    zone_labels = []
    zone_data = []
    zone_dict = dict(TicketPrice.ZONE_CHOICES)

    for item in ticket_zone_stats:
        code = item['zone']
        label = zone_dict.get(code, code) # Pobierz nazwę strefy
        zone_labels.append(label)
        zone_data.append(item['total'])

    # --- 4. BILETY WG TYPU (Liczba + Wykres Słupkowy) ---
    ticket_type_stats = Ticket.objects.values('ticket_type').annotate(total=Count('id'))
    type_labels = []
    type_data = []
    type_dict = dict(TicketPrice.TYPE_CHOICES)

    for item in ticket_type_stats:
        code = item['ticket_type']
        label = type_dict.get(code, code)
        type_labels.append(label)
        type_data.append(item['total'])

    # --- 5. DNI PRAC SERWISOWYCH (Liczba) ---
    # Musimy policzyć unikalne dni, w których trwał serwis.
    # Jeśli serwis trwał od 01.01 do 03.01 to są 3 dni.
    maintenances = Maintenance.objects.all()
    maintenance_days_set = set() # Używamy zbioru (set), żeby nie liczyć podwójnie nakładających się dat
    
    for m in maintenances:
        # Iterujemy od daty startu do daty końca
        current_day = m.start_date
        while current_day <= m.end_date:
            maintenance_days_set.add(current_day)
            current_day += timedelta(days=1)
            
    maintenance_days_count = len(maintenance_days_set)

    context = {
        'page_title': 'Raporty i Statystyki',
        'logged_in_user': logged_in_user, # Potrzebne do menu
        
        # Przekazujemy dane do szablonu (najlepiej jako listy, by łatwo użyć w JS)
        'gender_labels': json.dumps(gender_labels),
        'gender_data': json.dumps(gender_data),
        
        'age_labels': json.dumps(age_labels),
        'age_data': json.dumps(age_data),
        
        'zone_labels': json.dumps(zone_labels),
        'zone_data': json.dumps(zone_data),
        'total_tickets_zone': sum(zone_data),
        
        'type_labels': json.dumps(type_labels),
        'type_data': json.dumps(type_data),
        'total_tickets_type': sum(type_data),
        
        'maintenance_days_count': maintenance_days_count
    }
    return render(request, 'core/reports.html', context)

# ----------------------------------------------------------------------
# 3. NOWY WIDOK: ZAPIS NA NEWSLETTER DLA GOŚCI (FOOTER)
# ----------------------------------------------------------------------
def newsletter_signup(request):
    if request.method == 'POST':
        email = request.POST.get('email')
        if email:
            # Sprawdzamy, czy taki użytkownik (AppUser) istnieje, żeby go powiązać
            existing_user = AppUser.objects.filter(email=email).first()
            
            # Używamy get_or_create - jeśli już jest zapisany, nic się nie stanie, jeśli nie - doda go
            obj, created = NewsletterSubscriber.objects.get_or_create(
                email=email,
                defaults={'user': existing_user}
            )
            
            if created:
                messages.success(request, "Dziękujemy! Zapisano do newslettera.")
            else:
                messages.info(request, "Ten adres e-mail jest już na naszej liście.")
        else:
            messages.error(request, "Podaj poprawny adres e-mail.")
            
    # Przekierowujemy tam, skąd przyszedł użytkownik (np. strona główna)
    return redirect(request.META.get('HTTP_REFERER', 'home'))

# ----------------------------------------------------------------------
# 3. NOWY WIDOK: POBIERANIE POJEDYNCZEGO BILETU (PROFIL)
# ----------------------------------------------------------------------
def download_ticket(request, ticket_id):
    user_id = request.session.get('user_id')
    if not user_id:
        return redirect('login_user')
    
    # Pobieramy bilet upewniając się, że należy do usera
    ticket = get_object_or_404(Ticket, pk=ticket_id, user_id=user_id)
    
    # Generujemy PDF (lista jednoelementowa)
    pdf_buffer = generate_pdf_for_tickets([ticket])
    
    return FileResponse(
        pdf_buffer, 
        as_attachment=True, 
        filename=f'bilet_{ticket.ticket_code}.pdf'
    )