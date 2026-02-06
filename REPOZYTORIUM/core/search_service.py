# core/search_service.py
from sentence_transformers import SentenceTransformer, util
from django.urls import reverse
from .models import NewsArticle

# Ładujemy model raz (globalnie), aby nie ładować go przy każdym zapytaniu (to trwa)
# 'all-MiniLM-L6-v2' to lekki i szybki model, idealny do takich zastosowań
MODEL = SentenceTransformer('all-MiniLM-L6-v2')

def get_static_pages():
    """
    Definiuje 'statyczne' podstrony systemu, które chcemy przeszukiwać.
    Opisujemy słownie co tam jest, aby AI mogło to dopasować.
    """
    return [
        {
            'title': 'Strona Główna',
            'url': reverse('home'),
            'content': 'Witamy w Aquaparku. Informacje o obiekcie, godziny otwarcia, promocje, aktualności, status basenów i saun.',
            'type': 'Strona'
        },
        {
            'title': 'Kup Bilety / Cennik',
            'url': reverse('buy_tickets'),
            'content': 'Cennik biletów, zakup online, wybór strefy: basen, sauna, spa. Rezerwacja godziny wejścia. Bilety ulgowe i normalne.',
            'type': 'Usługa'
        },
        {
            'title': 'Profil Użytkownika',
            'url': reverse('user_profile'),
            'content': 'Panel klienta, twoje bilety, historia zamówień, edycja danych osobowych, zmiana hasła.',
            'type': 'Konto'
        },
        {
            'title': 'Rejestracja Konta',
            'url': reverse('register'),
            'content': 'Załóż nowe konto w systemie aquaparku, aby kupować bilety online.',
            'type': 'Konto'
        },
        # Jeśli masz stronę kontaktową, dodaj ją tutaj
    ]

def get_dynamic_pages():
    """
    Pobiera artykuły z bazy danych i formatuje je do wyszukiwania.
    """
    articles = NewsArticle.objects.all()
    pages = []
    for art in articles:
        pages.append({
            'title': art.title,
            'url': reverse('news_detail', args=[art.id]),
            'content': art.content, # Model wektorowy "przeczyta" treść artykułu
            'type': 'Aktualność'
        })
    return pages

def perform_vector_search(query, top_k=5):
    """
    Główna funkcja wyszukiwania.
    1. Pobiera wszystkie treści (statyczne + dynamiczne).
    2. Zamienia je na wektory.
    3. Zamienia zapytanie użytkownika na wektor.
    4. Znajduje najbardziej podobne treści.
    """
    if not query or len(query.strip()) < 2:
        return []

    # 1. Zbuduj bazę wiedzy (Corpus)
    static_data = get_static_pages()
    dynamic_data = get_dynamic_pages()
    all_documents = static_data + dynamic_data
    
    # Przygotuj teksty do wektoryzacji (Title + Content daje najlepszy kontekst)
    corpus_texts = [f"{doc['title']} {doc['content']}" for doc in all_documents]

    # 2. Wektoryzacja (Embeddings)
    # W dużej aplikacji te wektory trzymalibyśmy w bazie (np. PGVector),
    # tutaj dla uproszczenia generujemy je w locie (przy małej liczbie stron to błyskawiczne)
    corpus_embeddings = MODEL.encode(corpus_texts, convert_to_tensor=True)
    query_embedding = MODEL.encode(query, convert_to_tensor=True)

    # 3. Obliczenie podobieństwa (Cosine Similarity)
    # Zwraca listę wyników z punktacją (score)
    search_results = util.semantic_search(query_embedding, corpus_embeddings, top_k=top_k)[0]

    # 4. Formatowanie wyników
    final_results = []
    for result in search_results:
        idx = result['corpus_id']
        score = result['score']
        
        # Filtrujemy słabe dopasowania (np. poniżej 25% pewności)
        if score > 0.25:
            doc = all_documents[idx]
            final_results.append({
                'title': doc['title'],
                'url': doc['url'],
                'snippet': doc['content'][:150] + "...", # Krótki fragment
                'type': doc['type'],
                'score': round(score * 100, 1) # Procent dopasowania
            })
            
    return final_results