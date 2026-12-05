from django.shortcuts import render
from django.http import Http404
from django.db.models import Avg, Count, Q
from .services import search_books, get_book_details, get_book_editions
from .models import Book
from reviews.models import Review
from django.template.loader import render_to_string

def home_view(request):
    return render(request, 'books/home.html')

def book_search_view(request):
    query = request.GET.get('q', '').strip()
    language = request.GET.get('language', 'all')
    if language not in ('all', 'en', 'uk', 'ru'):
        language = 'all'
    books = []
    if query:
        books = search_books(
            query,
            limit=20,
            language=language
        )
    context = {
        'query': query,
        'books': books,
        'selected_language': language,
    }
    return render(request, 'books/search.html', context)

def book_detail_view(request, work_id):
    book = get_book_details(f"/works/{work_id}")
    if book is None:
        raise Http404("Book not found")
    selected_language = request.GET.get("language", "en")
    if selected_language not in ("en", "uk", "ru"):
        selected_language = "en"
    all_editions = get_book_editions(
        f"/works/{work_id}",
        limit=1000
    )
    editions = [
        edition for edition in all_editions
        if edition["language"] == selected_language
    ]
    available_languages = {
        language: any(
            edition["language"] == language
            for edition in all_editions
        )
        for language in ("en", "uk", "ru")
    }
    database_book, created = Book.objects.get_or_create(
        open_library_id=f"/works/{work_id}",
        defaults={
            'title': book['title'],
            'author': book.get('author') or '',
            'description': book.get('description') or '',
        }
    )
    all_reviews = Review.objects.filter(book=database_book)
    statistics = all_reviews.aggregate(
        average_rating=Avg('rating'),
        total_ratings=Count('id'),
        total_reviews=Count('id', filter=~Q(content=''))
    )
    average_rating = round(statistics['average_rating'] or 0, 1)
    total_ratings = statistics['total_ratings']
    total_reviews = statistics['total_reviews']
    rating_counts = {
        item['rating']: item['count']
        for item in all_reviews.order_by().values('rating').annotate(count=Count('id'))
    }
    rating_distribution = []
    for rating in range(5, 0, -1):
        count = rating_counts.get(rating, 0)
        percentage = round(count / total_ratings * 100, 1) if total_ratings else 0
        rating_distribution.append({
            'rating': rating,
            'count': count,
            'percentage': percentage
        })
    reviews = all_reviews.exclude(content='').select_related(
        'user', 'user__profile'
    ).prefetch_related(
        'replies__user__profile'
    ).annotate(
        total_likes=Count('likes', distinct=True),
        total_replies=Count('replies', distinct=True)
    )
    sort = request.GET.get('sort', 'newest')
    if sort == 'popular':
        reviews = reviews.order_by('-total_likes', '-created_at', '-id')
    elif sort == 'highest':
        reviews = reviews.order_by('-rating', '-created_at', '-id')
    elif sort == 'lowest':
        reviews = reviews.order_by('rating', '-created_at', '-id')
    elif sort == 'oldest':
        reviews = reviews.order_by('created_at', 'id')
    else:
        sort = 'newest'
        reviews = reviews.order_by('-created_at', '-id')
    user_review = None
    liked_review_ids = set()
    if request.user.is_authenticated:
        user_review = all_reviews.filter(user=request.user).first()
        liked_review_ids = set(
            all_reviews.filter(likes=request.user).values_list('id', flat=True)
        )
    context = {
        "book": book,
        "editions": editions,
        "selected_language": selected_language,
        "available_languages": available_languages,
        "database_book": database_book,
        "average_rating": average_rating,
        "total_ratings": total_ratings,
        "total_reviews": total_reviews,
        "rating_distribution": rating_distribution,
        "reviews": reviews[:3],
        "has_more_reviews": total_reviews > 3,
        "user_review": user_review,
        "liked_review_ids": liked_review_ids,
        "sort": sort,
    }
    return render(request, "books/detail.html", context)

def load_more_reviews(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    try:
        offset = int(request.GET.get('offset', 3))
    except (ValueError, TypeError):
        return JsonResponse({'error': 'Invalid offset.'}, status=400)
    if offset < 0:
        return JsonResponse({'error': 'Invalid offset.'}, status=400)
    sort = request.GET.get('sort', 'newest')
    reviews = Review.objects.filter(book=book).exclude(
        content=''
    ).select_related(
        'user', 'user__profile'
    ).prefetch_related(
        'replies__user__profile'
    ).annotate(
        total_likes=Count('likes', distinct=True),
        total_replies=Count('replies', distinct=True)
    )
    if sort == 'popular':
        reviews = reviews.order_by('-total_likes', '-created_at', '-id')
    elif sort == 'highest':
        reviews = reviews.order_by('-rating', '-created_at', '-id')
    elif sort == 'lowest':
        reviews = reviews.order_by('rating', '-created_at', '-id')
    elif sort == 'oldest':
        reviews = reviews.order_by('created_at', 'id')
    else:
        reviews = reviews.order_by('-created_at', '-id')
    total_reviews = reviews.count()
    next_reviews = list(reviews[offset:offset + 3])
    liked_review_ids = set()
    if request.user.is_authenticated:
        liked_review_ids = set(
            Review.objects.filter(
                id__in=[review.id for review in next_reviews],
                likes=request.user
            ).values_list('id', flat=True)
        )
    html = render_to_string(
        'reviews/partials/review_cards.html',
        {
            'reviews': next_reviews,
            'database_book': book,
            'liked_review_ids': liked_review_ids,
        },
        request=request
    )
    next_offset = offset + len(next_reviews)
    return JsonResponse({
        'html': html,
        'next_offset': next_offset,
        'has_more': next_offset < total_reviews,
        'total_reviews': total_reviews
    })