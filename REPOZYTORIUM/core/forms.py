# core/forms.py
from django import forms
# Tutaj musimy zaimportować WSZYSTKIE modele używane w formularzach
from .models import (
    AppUser, 
    DailyOpeningHours, 
    ZoneCapacity, 
    TicketPrice, 
    NewsArticle, # <-- Tego brakowało
    JobOffer     # <-- Tego pewnie też
)

class NewsArticleForm(forms.ModelForm):
    class Meta:
        model = NewsArticle
        fields = ['title', 'thumbnail', 'content']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'Wpisz tytuł...'}),
            'content': forms.Textarea(attrs={'class': 'form-control', 'placeholder': 'Treść artykułu...', 'id': 'editor'}), # id=editor dla TinyMCE
            # Thumbnail jest obsługiwany domyślnie jako file input
        }
        labels = {
            'thumbnail': 'Miniatura (Opcjonalnie)'
        }

class JobOfferForm(forms.ModelForm):
    class Meta:
        model = JobOffer
        fields = ['title', 'category', 'salary_range', 'start_date', 'description', 'requirements', 'is_active']
        widgets = {
            'title': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'np. Ratownik Wodny'}),
            'category': forms.Select(attrs={'class': 'form-control'}),
            'salary_range': forms.TextInput(attrs={'class': 'form-control', 'placeholder': 'np. 30.00 zł/h brutto'}),
            'start_date': forms.DateInput(attrs={'class': 'form-control', 'type': 'date'}),
            
            # Zwykłe pola tekstowe (bez TinyMCE)
            'description': forms.Textarea(attrs={'class': 'form-control', 'rows': 8, 'placeholder': 'Opisz, na czym polega ta praca...'}),
            'requirements': forms.Textarea(attrs={'class': 'form-control', 'rows': 8, 'placeholder': '- Wymaganie 1\n- Wymaganie 2\n- Wymaganie 3'}),
            
            'is_active': forms.CheckboxInput(attrs={'class': 'form-check-input'})
        }
        labels = {
            'is_active': 'Oferta widoczna na stronie?'
        }

class StaffCreationForm(forms.ModelForm):
    """Formularz do tworzenia pracowników/adminów"""
    password = forms.CharField(widget=forms.PasswordInput, label="Hasło")
    
    class Meta:
        model = AppUser
        fields = ['email', 'first_name', 'last_name', 'phone_number', 'role', 'password']
        widgets = {
            'role': forms.Select(choices=[('employee', 'Pracownik'), ('admin', 'Administrator')]),
        }

class DailyHoursForm(forms.ModelForm):
    class Meta:
        model = DailyOpeningHours
        fields = ['date', 'start_hour', 'end_hour', 'is_closed', 'reason']
        widgets = {
            'date': forms.DateInput(attrs={'type': 'date'}),
            'start_hour': forms.TimeInput(attrs={'type': 'time'}),
            'end_hour': forms.TimeInput(attrs={'type': 'time'}),
        }

class ZoneCapacityForm(forms.ModelForm):
    class Meta:
        model = ZoneCapacity
        fields = ['zone', 'capacity', 'change_type', 'last_change_reason']

class UserSearchForm(forms.Form):
    query = forms.CharField(label="Szukaj klienta (Email, Tel, Nazwisko)", required=False)

class GateCheckForm(forms.Form):
    ticket_code = forms.CharField(
        label="", 
        max_length=50, 
        widget=forms.TextInput(attrs={
            'class': 'gate-input', 
            'placeholder': 'Zeskanuj bilet lub wpisz kod (TKT-...)',
            'autofocus': 'autofocus'
        })
    )

class PasswordResetRequestForm(forms.Form):
    email = forms.EmailField(
        label="Adres e-mail", 
        widget=forms.EmailInput(attrs={'class': 'form-control', 'placeholder': 'np. jan@kowalski.pl'})
    )

class SetNewPasswordForm(forms.Form):
    new_password = forms.CharField(
        label="Nowe hasło", 
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Minimum 8 znaków'})
    )
    confirm_password = forms.CharField(
        label="Powtórz hasło", 
        widget=forms.PasswordInput(attrs={'class': 'form-control', 'placeholder': 'Powtórz hasło'})
    )

    def clean(self):
        cleaned_data = super().clean()
        p1 = cleaned_data.get("new_password")
        p2 = cleaned_data.get("confirm_password")

        if p1 and p2 and p1 != p2:
            raise forms.ValidationError("Hasła nie są identyczne.")
        if p1 and len(p1) < 8:
            raise forms.ValidationError("Hasło musi mieć co najmniej 8 znaków.")
        return cleaned_data