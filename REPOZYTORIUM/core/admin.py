# core/admin.py
from django.contrib import admin
from .models import (
    AppUser, Ticket, Maintenance, Holiday, TicketPrice, 
    NewsletterSubscriber, Promotion, InventoryItem, 
    FacilitySettings, ZoneCapacity, Reservation # <-- Dodane
)

# Rejestracja FacilitySettings (jako singleton - jedna konfiguracja)
@admin.register(FacilitySettings)
class FacilitySettingsAdmin(admin.ModelAdmin):
    list_display = ('start_hour', 'end_hour', 'slot_interval')

# Rejestracja ZoneCapacity
@admin.register(ZoneCapacity)
class ZoneCapacityAdmin(admin.ModelAdmin):
    list_display = ('zone', 'capacity')

# Aktualizacja TicketAdmin o nowe pola czasu
@admin.register(Ticket)
class TicketAdmin(admin.ModelAdmin):
    list_display = ('ticket_code', 'user', 'date', 'start_time', 'end_time', 'zone', 'status')
    list_filter = ('date', 'zone', 'status')
    search_fields = ('ticket_code', 'user__email')

# Aktualizacja MaintenanceAdmin
@admin.register(Maintenance)
class MaintenanceAdmin(admin.ModelAdmin):
    list_display = ('zone', 'start_date', 'end_date', 'description')

@admin.register(Reservation)
class ReservationAdmin(admin.ModelAdmin):
    list_display = ('name', 'zone', 'date', 'start_time', 'end_time', 'reserved_seats')
    list_filter = ('zone', 'date')
    search_fields = ('name',)

# Pozostałe rejestracje (jeśli nie były używane dekoratory @admin.register wcześniej)
admin.site.register(AppUser)
# admin.site.register(TicketPrice) <--- Jeśli używasz dekoratorów wyżej, usuń duble
admin.site.register(TicketPrice)
admin.site.register(Holiday)
admin.site.register(NewsletterSubscriber)
admin.site.register(Promotion)
admin.site.register(InventoryItem)