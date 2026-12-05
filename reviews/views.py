from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse, HttpResponseForbidden
from django.views.decorators.http import require_POST
from django.db.models import Avg, Count, Q
from books.models import Book
from .models import Review, ReviewReply
from .forms import ReviewForm, ReviewReplyForm
from django.urls import reverse
from django.utils.http import urlencode
from django.template.loader import render_to_string

def get_book_reviews_url(book, language='en'):
    if language not in ('en', 'uk', 'ru'):
        language = 'en'
    if book.open_library_id:
        work_id = book.open_library_id.split('/')[-1]
        url = reverse('book_detail', kwargs={'work_id': work_id})
        return f"{url}?{urlencode({'language': language})}#book-reviews"
    return reverse('book_reviews', kwargs={'book_id': book.id})

def book_reviews_view(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    all_reviews = Review.objects.filter(book=book)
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
        for item in all_reviews.values('rating').annotate(count=Count('id'))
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
        'likes', 'replies__user__profile'
    ).annotate(
        total_likes=Count('likes', distinct=True),
        total_replies=Count('replies', distinct=True)
    )
    sort = request.GET.get('sort', 'newest')
    if sort == 'popular':
        reviews = reviews.order_by('-total_likes', '-created_at')
    elif sort == 'highest':
        reviews = reviews.order_by('-rating', '-created_at')
    elif sort == 'lowest':
        reviews = reviews.order_by('rating', '-created_at')
    elif sort == 'oldest':
        reviews = reviews.order_by('created_at')
    else:
        sort = 'newest'
        reviews = reviews.order_by('-created_at')
    user_review = None
    liked_review_ids = set()
    if request.user.is_authenticated:
        user_review = all_reviews.filter(user=request.user).first()
        liked_review_ids = set(
            all_reviews.filter(likes=request.user).values_list('id', flat=True)
        )
    context = {
        'book': book,
        'reviews': reviews,
        'average_rating': average_rating,
        'total_ratings': total_ratings,
        'total_reviews': total_reviews,
        'rating_distribution': rating_distribution,
        'user_review': user_review,
        'liked_review_ids': liked_review_ids,
        'review_form': ReviewForm(instance=user_review),
        'reply_form': ReviewReplyForm(),
        'sort': sort
    }
    return render(request, 'reviews/book_reviews.html', context)

@login_required
def review_create_view(request, book_id):
    book = get_object_or_404(Book, id=book_id)
    existing_review = Review.objects.filter(
        user=request.user, book=book
    ).first()
    language = request.GET.get('language', 'en')
    if request.method == 'POST':
        form = ReviewForm(request.POST, instance=existing_review)
        if form.is_valid():
            review = form.save(commit=False)
            review.user = request.user
            review.book = book
            review.save()
            return redirect(get_book_reviews_url(book, language))
    else:
        form = ReviewForm(instance=existing_review)
    return render(request, 'reviews/review_form.html', {
        'form': form,
        'book': book,
        'review': existing_review,
        'back_url': get_book_reviews_url(book, language)
    })

@login_required
@require_POST
def review_delete_view(request, review_id):
    review = get_object_or_404(Review, id=review_id)
    if review.user != request.user and not request.user.is_staff:
        return HttpResponseForbidden('Permission denied.')
    book = review.book
    review.delete()
    return redirect(get_book_reviews_url(
        book, request.GET.get('language', 'en')
    ))

@login_required
@require_POST
def review_like_view(request, review_id):
    review = get_object_or_404(Review, id=review_id)
    if review.likes.filter(id=request.user.id).exists():
        review.likes.remove(request.user)
        liked = False
    else:
        review.likes.add(request.user)
        liked = True
    return JsonResponse({
        'liked': liked,
        'likes_count': review.likes.count()
    })

@login_required
@require_POST
def review_reply_view(request, review_id):
    review = get_object_or_404(Review, id=review_id)
    form = ReviewReplyForm(request.POST)
    if not review.content:
        return JsonResponse({
            'error': 'This rating has no written review.'
        }, status=400)
    if form.is_valid():
        reply = form.save(commit=False)
        reply.user = request.user
        reply.review = review
        reply.save()
        return redirect(get_book_reviews_url(
            review.book, request.GET.get('language', 'en')
        ))
    return JsonResponse({'errors': form.errors}, status=400)

@login_required
@require_POST
def review_reply_delete_view(request, reply_id):
    reply = get_object_or_404(ReviewReply, id=reply_id)
    if reply.user != request.user and not request.user.is_staff:
        return HttpResponseForbidden('Permission denied.')
    book = reply.review.book
    reply.delete()
    return redirect(get_book_reviews_url(
        book, request.GET.get('language', 'en')
    ))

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