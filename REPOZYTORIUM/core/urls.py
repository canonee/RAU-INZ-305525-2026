# core/urls.py

from django.urls import path
from . import views

urlpatterns = [
    path('', views.home, name='home'),         # Strona główna
    path('register/', views.register, name='register'), # Strona rejestracji
]