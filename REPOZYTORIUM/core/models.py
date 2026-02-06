# core/models.py
from django.db import models
from django.contrib.auth.models import AbstractBaseUser, PermissionsMixin, BaseUserManager
from django.utils import timezone
from datetime import time
import uuid
from django.conf import settings
from datetime import datetime, timedelta

# 1. NOWY MODEL: Ustawienia Obiektu
class FacilitySettings(models.Model):
    start_hour = models.TimeField(verbose_name="Godzina otwarcia", default=time(8, 0))
    end_hour = models.TimeField(verbose_name="Godzina zamknięcia", default=time(22, 0))
    slot_interval = models.IntegerField(verbose_name="Interwał wejść (minuty)", default=60, help_text="Co ile minut można wejść (np. 30 lub 60)")

    class Meta:
        verbose_name = "Konfiguracja Obiektu"
        verbose_name_plural = "Konfiguracja Obiektu"

    def __str__(self):
        return f"Ustawienia: {self.start_hour.strftime('%H:%M')} - {self.end_hour.strftime('%H:%M')} (co {self.slot_interval} min)"

# 2. NOWY MODEL: Limity Stref
class ZoneCapacity(models.Model):
    TYPE_CHOICES = [
        ('permanent', 'Zmiana Stała'),
        ('temporary', 'Zmiana Tymczasowa (Awaria/Remont)'),
    ]
    ZONE_CHOICES = [
        ('pool', 'Basen'),
        ('sauna', 'Sauna'),
        ('spa', 'SPA'),
    ]
    zone = models.CharField(max_length=10, choices=ZONE_CHOICES, unique=True, verbose_name="Strefa")
    capacity = models.IntegerField(verbose_name="Maksymalna liczba osób", default=50)
    
    # Nowe pola
    last_change_reason = models.CharField(max_length=200, blank=True, verbose_name="Powód zmiany", default="Ustawienie początkowe")
    change_type = models.CharField(max_length=20, choices=TYPE_CHOICES, default='permanent', verbose_name="Typ zmiany")
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Limit Strefy"
        verbose_name_plural = "Limity Stref"

    def __str__(self):
        return f"{self.get_zone_display()}: {self.capacity}"


# --- ISTNIEJĄCE MODELE (Niektóre bez zmian, niektóre zaktualizowane) ---

# 1. Customowy Manager (Niezbędny do obsługi logowania emailem i createsuperuser)
class AppUserManager(BaseUserManager):
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Adres email jest wymagany')
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser musi mieć is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser musi mieć is_superuser=True.')

        return self.create_user(email, password, **extra_fields)

# 2. Model Użytkownika
class AppUser(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True, verbose_name="Adres email")
    first_name = models.CharField(max_length=30, verbose_name="Imię")
    last_name = models.CharField(max_length=30, verbose_name="Nazwisko")
    phone_number = models.CharField(max_length=15, blank=True, null=True, verbose_name="Telefon")
    
    # --- DODAJ PONIŻSZĄ SEKCJĘ ---
    GENDER_CHOICES = [
        ('M', 'Mężczyzna'),
        ('F', 'Kobieta'),
        ('O', 'Inne'),
    ]
    gender = models.CharField(max_length=1, choices=GENDER_CHOICES, blank=True, null=True, verbose_name="Płeć")
    
    # --- DODAJ TO: WIEK ---
    AGE_CHOICES = [
        ('under_18', 'Poniżej 18'),
        ('18_25', '18-25 lat'),
        ('26_35', '26-35 lat'),
        ('36_50', '36-59 lat'),
        ('60_plus', 'Powyżej 60 lat'),
    ]
    age_range = models.CharField(max_length=10, choices=AGE_CHOICES, blank=True, null=True, verbose_name="Przedział wiekowy")
    
    # Role w systemie
    ROLE_CHOICES = [
        ('client', 'Klient'),
        ('employee', 'Pracownik'),
        ('manager', 'Kierownik'),
        ('admin', 'Administrator'),
    ]
    role = models.CharField(max_length=20, choices=ROLE_CHOICES, default='client')
    
    # Pola wymagane przez Django
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False) # Czy może wejść do panelu admina Django
    date_joined = models.DateTimeField(default=timezone.now)

    # Konfiguracja logowania
    objects = AppUserManager() # Podpinamy nasz manager

    USERNAME_FIELD = 'email' # Logujemy się emailem
    REQUIRED_FIELDS = ['first_name', 'last_name'] # Pola wymagane przy createsuperuser (poza email i hasłem)

    def __str__(self):
        return self.email

class Holiday(models.Model):
    date = models.DateField(unique=True, verbose_name="Data świąteczna")
    name = models.CharField(max_length=100, verbose_name="Nazwa święta")
    def __str__(self): return f"{self.date} - {self.name}"

class TicketPrice(models.Model):
    ZONE_CHOICES = [('pool', 'Sam Basen'), ('sauna', 'Same Sauny'), ('spa', 'Samo SPA (Ganbanyoku)')]
    DURATION_CHOICES = [('30min', '30 Minut'), ('1h', '1 Godzina'), ('2h', '2 Godziny'), ('3h', '3 Godziny')]
    TYPE_CHOICES = [('normal', 'Normalny'), ('reduced', 'Ulgowy'), ('child', 'Dziecięcy')]
    DAY_TYPE_CHOICES = [('weekday', 'Poniedziałek-Piątek'), ('weekend', 'Weekend/Święto')]

    zone = models.CharField(max_length=10, choices=ZONE_CHOICES)
    duration = models.CharField(max_length=10, choices=DURATION_CHOICES)
    ticket_type = models.CharField(max_length=10, choices=TYPE_CHOICES)
    day_type = models.CharField(max_length=10, choices=DAY_TYPE_CHOICES)
    price = models.DecimalField(max_digits=6, decimal_places=2, verbose_name="Cena (PLN)")

    def __str__(self): return f"{self.zone} | {self.duration} -> {self.price} zł"

class Ticket(models.Model):
    # Rozszerzamy statusy
    STATUS_CHOICES = [
        ('active', 'Aktywny (Opłacony)'),
        ('inside', 'W Obiekcie (Wejście)'),   # <-- NOWY STATUS
        ('completed', 'Zakończony (Wyjście)'),# <-- NOWY STATUS
        ('archived', 'Archiwalny'),
        ('cancelled', 'Anulowany')
    ]
    # ... (TYPE_CHOICES, DURATION_CHOICES, ZONE_CHOICES bez zmian) ...

    user = models.ForeignKey(AppUser, on_delete=models.CASCADE, verbose_name="Użytkownik")
    date = models.DateField(verbose_name="Data Wizyty")
    start_time = models.TimeField(null=True, blank=True, verbose_name="Godzina Wejścia (Plan)")
    end_time = models.TimeField(null=True, blank=True, verbose_name="Godzina Wyjścia (Plan)")
    
    # NOWE POLA: Rejestracja rzeczywistego czasu
    actual_entry_time = models.DateTimeField(null=True, blank=True, verbose_name="Faktyczne Wejście")
    actual_exit_time = models.DateTimeField(null=True, blank=True, verbose_name="Faktyczne Wyjście")

    duration = models.CharField(max_length=10, choices=TicketPrice.DURATION_CHOICES, verbose_name="Czas pobytu")
    zone = models.CharField(max_length=10, choices=TicketPrice.ZONE_CHOICES, verbose_name="Strefa")
    ticket_type = models.CharField(max_length=10, choices=TicketPrice.TYPE_CHOICES, verbose_name="Typ biletu")
    status = models.CharField(max_length=10, choices=STATUS_CHOICES, default='active', verbose_name="Status")
    price = models.DecimalField(max_digits=6, decimal_places=2, verbose_name="Cena", default=0.00)
    purchase_date = models.DateTimeField(auto_now_add=True, verbose_name="Data Zakupu")
    ticket_code = models.CharField(max_length=32, unique=True, blank=True, null=True, verbose_name="Kod Biletu")

    def __str__(self):
        return f"Bilet {self.ticket_code}"

    def save(self, *args, **kwargs):
        if not self.ticket_code:
            random_part = uuid.uuid4().hex[:8].upper()
            self.ticket_code = f"TKT-{random_part}"
        super().save(*args, **kwargs)

class Maintenance(models.Model):
    ZONE_CHOICES = TicketPrice.ZONE_CHOICES
    
    # 4. ZMIANA W MAINTENANCE: DateTimeField zamiast DateField
    start_date = models.DateTimeField(verbose_name="Początek prac (Data i Czas)")
    end_date = models.DateTimeField(verbose_name="Koniec prac (Data i Czas)")
    
    reason = models.CharField(max_length=255, blank=True, null=True, verbose_name="Powód")
    
    zone = models.CharField(max_length=10, choices=ZONE_CHOICES, verbose_name="Strefa wyłączona")
    description = models.CharField(max_length=200, verbose_name="Powód/Opis", blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Serwis: {self.get_zone_display()} ({self.start_date} - {self.end_date})"

class NewsletterSubscriber(models.Model):
    email = models.EmailField(unique=True)
    user = models.ForeignKey(AppUser, on_delete=models.SET_NULL, null=True, blank=True)
    subscribed_at = models.DateTimeField(auto_now_add=True)
    def __str__(self): return self.email

class Promotion(models.Model):
    ZONE_CHOICES = [('all', 'Wszystkie'), ('pool', 'Basen'), ('sauna', 'Sauna'), ('spa', 'SPA')]
    name = models.CharField(max_length=100)
    code = models.CharField(max_length=50, blank=True, null=True)
    discount_percentage = models.IntegerField()
    zone = models.CharField(max_length=10, choices=ZONE_CHOICES, default='all')
    start_date = models.DateField()
    end_date = models.DateField()
    active = models.BooleanField(default=True)
    def __str__(self): return self.name

# InventoryItem (Bez zmian lub upewnij się, że tak wygląda)
class InventoryItem(models.Model):
    CATEGORY_CHOICES = [('pool', 'Basen'), ('sauna', 'Sauna'), ('spa', 'SPA'), ('general', 'Ogólne')]
    UNIT_CHOICES = [('szt', 'szt.'), ('kg', 'kg'), ('l', 'litr'), ('op', 'opak.')]
    name = models.CharField(max_length=100, verbose_name="Nazwa produktu")
    category = models.CharField(max_length=10, choices=CATEGORY_CHOICES, verbose_name="Kategoria")
    quantity = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Ilość")
    min_quantity = models.DecimalField(max_digits=10, decimal_places=2, verbose_name="Min. wymagane")
    unit = models.CharField(max_length=5, choices=UNIT_CHOICES, default='szt', verbose_name="Jednostka")
    last_updated = models.DateTimeField(auto_now=True)
    
    def __str__(self): return self.name

# --- NOWY MODEL: Logi Magazynowe (DODAJ TO) ---
class InventoryLog(models.Model):
    ACTION_CHOICES = [('add', 'Przyjęcie (+)'), ('remove', 'Wydanie (-)')]
    
    item = models.ForeignKey(InventoryItem, on_delete=models.CASCADE, related_name='logs')
    user = models.ForeignKey(AppUser, on_delete=models.SET_NULL, null=True, verbose_name="Pracownik")
    action = models.CharField(max_length=10, choices=ACTION_CHOICES)
    quantity_changed = models.DecimalField(max_digits=10, decimal_places=2)
    reason = models.CharField(max_length=200, verbose_name="Powód")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

class Reservation(models.Model):
    ZONE_CHOICES = [
        ('pool', 'Basen'),
        ('sauna', 'Sauna'),
        ('spa', 'SPA'),
    ]
    
    name = models.CharField(max_length=100, verbose_name="Nazwa rezerwacji", help_text="np. Szkoła Pływania Delfin")
    zone = models.CharField(max_length=10, choices=ZONE_CHOICES, verbose_name="Strefa")
    date = models.DateField(verbose_name="Data")
    start_time = models.TimeField(verbose_name="Godzina od")
    end_time = models.TimeField(verbose_name="Godzina do")
    reserved_seats = models.IntegerField(verbose_name="Zajęte miejsca", default=10, help_text="Ile miejsc zabiera ta rezerwacja z puli ogólnej")
    
    description = models.TextField(blank=True, verbose_name="Uwagi")

    class Meta:
        verbose_name = "Rezerwacja Specjalna"
        verbose_name_plural = "Rezerwacje Specjalne (Grupy/Zajęcia)"

    def __str__(self):
        return f"{self.name} ({self.date} {self.start_time}-{self.end_time})"

class NewsArticle(models.Model):
    title = models.CharField(max_length=200, verbose_name="Tytuł")
    content = models.TextField(verbose_name="Treść Artykułu")
    # ImageField wymaga biblioteki Pillow
    thumbnail = models.ImageField(upload_to='news_thumbnails/', verbose_name="Miniaturka", blank=True, null=True)
    author = models.ForeignKey(AppUser, on_delete=models.SET_NULL, null=True, verbose_name="Autor")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="Utworzono")
    updated_at = models.DateTimeField(auto_now=True, verbose_name="Zaktualizowano")

    class Meta:
        verbose_name = "Artykuł"
        verbose_name_plural = "Aktualności"
        ordering = ['-created_at'] # Najnowsze na górze

    def __str__(self):
        return self.title

class JobOffer(models.Model):
    CATEGORY_CHOICES = [
        ('lifeguard', 'Ratownictwo Wodne'),
        ('service', 'Obsługa Klienta / Recepcja'),
        ('gastronomy', 'Gastronomia'),
        ('tech', 'Techniczne / Sprzątanie'),
        ('admin', 'Administracja / Biuro'),
    ]

    title = models.CharField(max_length=200, verbose_name="Nazwa stanowiska")
    category = models.CharField(max_length=20, choices=CATEGORY_CHOICES, verbose_name="Kategoria")
    salary_range = models.CharField(max_length=100, verbose_name="Wynagrodzenie (brutto)", help_text="np. 4500 - 5500 PLN")
    start_date = models.DateField(verbose_name="Planowany start", null=True, blank=True)
    
    # Pola tekstowe (bez HTML w bazie)
    description = models.TextField(verbose_name="Opis stanowiska")
    requirements = models.TextField(verbose_name="Wymagania")
    
    created_at = models.DateTimeField(auto_now_add=True)
    is_active = models.BooleanField(default=True, verbose_name="Aktualne")

    class Meta:
        verbose_name = "Oferta Pracy"
        verbose_name_plural = "Oferty Pracy"
        ordering = ['-created_at']

    def __str__(self):
        return self.title

# NOWY MODEL: Wyjątki w godzinach otwarcia (np. Wigilia, Nowy Rok)
class DailyOpeningHours(models.Model):
    date = models.DateField(unique=True, verbose_name="Data")
    start_hour = models.TimeField(verbose_name="Otwarcie", null=True, blank=True)
    end_hour = models.TimeField(verbose_name="Zamknięcie", null=True, blank=True)
    is_closed = models.BooleanField(default=False, verbose_name="Zamknięte całkowicie")
    reason = models.CharField(max_length=100, blank=True, verbose_name="Powód (opcjonalnie)")

    def __str__(self):
        return f"{self.date}: {self.reason or 'Zmiana godzin'}"

class PasswordResetToken(models.Model):
    user = models.ForeignKey(AppUser, on_delete=models.CASCADE, verbose_name="Użytkownik")
    token = models.UUIDField(default=uuid.uuid4, editable=False, unique=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def is_valid(self):
        # Obliczamy datę wygaśnięcia
        expiration_date = self.created_at + timedelta(days=settings.PASSWORD_RESET_TIMEOUT_DAYS)
        
        # Używamy timezone.now() zamiast datetime.now().replace(tzinfo=timezone.utc)
        # timezone.now() jest bezpieczne i zgodne z nowym Django
        return timezone.now() < expiration_date