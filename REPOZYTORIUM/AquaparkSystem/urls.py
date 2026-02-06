from django.contrib import admin
from django.urls import path
from django.conf import settings             # <-- Ważne
from django.conf.urls.static import static   # <-- Ważne
from core import views

urlpatterns = [
    path('admin/', admin.site.urls),
    
    # Auth
    path('', views.home, name='home'),
    path('register/', views.register, name='register'),
    path('login/', views.login_user, name='login_user'),
    path('logout/', views.logout_user, name='logout_user'),
    
    # Profil i Zarządzanie
    path('profile/', views.user_profile, name='user_profile'),
    path('change-password/', views.change_password, name='change_password'),
    path('delete-user/<int:user_id>/', views.delete_user, name='delete_user'),
    path('management/', views.management_panel, name='management'),
    
    # Akcje Panelu Zarządzania
    path('management/prices/', views.update_prices, name='update_prices'),
    path('management/hours/', views.update_daily_hours, name='update_daily_hours'),
    path('management/capacity/', views.update_capacity, name='update_capacity'),
    path('management/staff/add/', views.create_staff, name='create_staff'),
    path('management/user/<int:user_id>/', views.manage_user, name='manage_user'),
    path('management/inventory/', views.update_inventory_quick, name='update_inventory_quick'),
    path('management/inventory/stock/', views.manage_inventory_stock, name='manage_inventory_stock'),

    # Bilety i Płatności
    path('buy-tickets/', views.buy_tickets, name='buy_tickets'),
    path('payment-summary/', views.payment_summary, name='payment_summary'),
    path('process-payment/', views.process_payment, name='process_payment'),
    path('download-ticket/<int:ticket_id>/', views.download_ticket, name='download_ticket'),
    path('cancel-ticket/<int:ticket_id>/', views.cancel_ticket, name='cancel_ticket'),
    path('api/get-slots/', views.get_slots_api, name='get_slots_api'),
    
    # Operacyjne (POS, Bramka, Raporty)
    path('pos/', views.pos_panel, name='pos_panel'),
    path('gate/', views.gate_check, name='gate_check'),
    path('reports/', views.reports_dashboard, name='reports'),
    path('generate-report/', views.generate_report_pdf, name='generate_report_pdf'),
    path('reports/pdf/', views.generate_report_pdf, name='generate_report_pdf'),
    
    # Marketing i Inne
    path('newsletter-signup/', views.newsletter_signup, name='newsletter_signup'),
    path('add-maintenance/', views.add_maintenance, name='add_maintenance'),
    path('add-promotion/', views.add_promotion, name='add_promotion'),

    # Reset Hasła
    path('forgot-password/', views.forgot_password, name='forgot_password'),
    path('reset-password/<uuid:token>/', views.reset_password_confirm, name='reset_password_confirm'),

    # Aktualności (CMS)
    path('news/', views.news_list, name='news_list'),
    path('news/add/', views.add_news, name='add_news'),
    path('news/<int:article_id>/', views.news_detail, name='news_detail'),

    # Kariera
    path('careers/', views.jobs_list, name='jobs_list'),
    path('careers/add/', views.add_job, name='add_job'),
    path('careers/<int:job_id>/', views.job_detail, name='job_detail'),

    # Strony Statyczne & Szukanie
    path('about/', views.about_us, name='about_us'),
    path('attractions/', views.attractions, name='attractions'),
    path('faq/', views.faq, name='faq'),
    path('search/', views.search_view, name='search_view'),
    
    path('jobs/delete/<int:job_id>/', views.delete_job, name='delete_job'),
    path('news/delete/<int:article_id>/', views.delete_news, name='delete_news'),
]

# TO JEST KLUCZOWE DLA CSS I ZDJĘĆ:
if settings.DEBUG:
    from django.conf.urls.static import static
    
    # Obsługa Media (zdjęcia)
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
    
    # Obsługa Static (CSS/JS) - wersja bezpieczna
    urlpatterns += static(settings.STATIC_URL, document_root=settings.STATICFILES_DIRS[0] if settings.STATICFILES_DIRS else settings.BASE_DIR / 'static')