from django.shortcuts import render, redirect
from django.contrib.auth.decorators import login_required
from .models import LibraryBook
from .forms import LibraryBookForm
from django.http import JsonResponse
from books.services import search_books, get_book_details
import re
from books.models import Book
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.db import transaction
from .models import ReadingSession
from django.db.models import Count


@login_required
def library_view(request):

    books = LibraryBook.objects.filter(user=request.user)

    if request.method == 'POST':

        form = LibraryBookForm(request.POST)

        if form.is_valid():

            library_book = form.save(commit=False)
            library_book.user = request.user

            open_library_id = request.POST.get(
                'open_library_id', ''
            ).strip()

            if re.fullmatch(r'/works/OL\d+W', open_library_id):

                details = get_book_details(open_library_id)

                if details:

                    book, created = Book.objects.get_or_create(
                        open_library_id=open_library_id,
                        defaults={
                            'title': details['title'],
                            'author': library_book.author,
                            'description': details.get('description', ''),
                            'first_publish_year': library_book.publish_year,
                        }
                    )

                    library_book.book = book

                    library_book.cover_url = (
                        details.get('cover_url') or ''
                    )

            if library_book.status == 'read':
                library_book.current_page = library_book.total_pages

            library_book.save()

            return redirect('my_library')

    else:

        form = LibraryBookForm()

    return render(
        request,
        'book_library/library.html',
        {
            'books': books,
            'form': form,
        }
    )

@login_required
def library_book_search(request):

    query = request.GET.get('q', '').strip()

    if len(query) < 2:
        return JsonResponse({'books': []})

    books = search_books(
        query=query,
        limit=8,
        language='all'
    )

    return JsonResponse({'books': books})

@login_required
def library_book_details(request):

    open_library_id = request.GET.get(
        'open_library_id', ''
    ).strip()

    if not open_library_id.startswith('/works/'):
        return JsonResponse(
            {'error': 'Invalid book ID'},
            status=400
        )

    details = get_book_details(open_library_id)

    if details is None:
        return JsonResponse(
            {'error': 'Book details not found'},
            status=404
        )

    return JsonResponse(details)

@login_required
def library_book_info(request, book_id):

    book = get_object_or_404(
        LibraryBook,
        id=book_id,
        user=request.user
    )

    active_session = ReadingSession.objects.filter(
        library_book=book,
        finished_at__isnull=True
    ).first()

    return JsonResponse({
        'id': book.id,

        'statistics_url': reverse(
            'reading_statistics',
            args=[book.id]
        ),

        'start_reading_url': reverse(
            'start_reading',
            args=[book.id]
        ),

        'finish_reading_url': reverse(
            'finish_reading',
            args=[book.id]
        ),

        'active_session': {
            'id': active_session.id,
            'started_at': active_session.started_at.isoformat(),
            'start_page': active_session.start_page,
        } if active_session else None,

        'edit_url': reverse(
            'library_book_edit',
            args=[book.id]
        ),

        'delete_url': reverse(
            'library_book_delete',
            args=[book.id]
        ),

        'title': book.title,
        'author': book.author,
        'description': book.description,
        'publish_year': book.publish_year,
        'genre': book.get_genre_display(),
        'genre_symbol': book.genre_symbol,
        'total_pages': book.total_pages,
        'current_page': book.current_page,
        'status': book.status,
        'status_display': book.get_status_display(),
        'rating': book.rating,
        'review': book.review,
        'spine_color': book.spine_color,
        'cover_url': book.cover_url,
        'reading_progress': book.reading_progress,
    })

@login_required
def library_book_edit(request, book_id):

    book = get_object_or_404(
        LibraryBook,
        id=book_id,
        user=request.user
    )

    if request.method == 'POST':

        form = LibraryBookForm(
            request.POST,
            instance=book
        )

        if form.is_valid():

            library_book = form.save(commit=False)

            if library_book.status == 'read':

                library_book.current_page = library_book.total_pages

            elif library_book.current_page > library_book.total_pages:

                library_book.current_page = library_book.total_pages

            library_book.save()

            return redirect('my_library')

    else:

        form = LibraryBookForm(instance=book)

    return render(
        request,
        'book_library/book_edit.html',
        {
            'form': form,
            'book': book,
        }
    )

@login_required
def library_book_delete(request, book_id):

    book = get_object_or_404(
        LibraryBook,
        id=book_id,
        user=request.user
    )

    if request.method == 'POST':

        book.delete()

        return redirect('my_library')

    return render(
        request,
        'book_library/book_delete.html',
        {
            'book': book,
        }
    )

@login_required
@require_POST
@transaction.atomic
def start_reading(request, book_id):

    book = get_object_or_404(
        LibraryBook,
        id=book_id,
        user=request.user
    )

    if book.status == 'read':

        return JsonResponse({
            'error': 'This book is already completed.'
        }, status=400)

    try:

        start_page = int(
            request.POST.get(
                'start_page',
                book.current_page
            )
        )

    except (ValueError, TypeError):

        return JsonResponse({
            'error': 'Invalid page number.'
        }, status=400)

    if not 0 <= start_page < book.total_pages:

        return JsonResponse({
            'error': 'Invalid starting page.'
        }, status=400)

    session, created = ReadingSession.objects.get_or_create(
        library_book=book,
        finished_at__isnull=True,
        defaults={
            'start_page': start_page,
            'started_at': timezone.now(),
        }
    )

    if not created:

        return JsonResponse({
            'error': 'A reading session is already active.'
        }, status=400)

    book.status = 'reading'
    book.current_page = start_page

    book.save(
        update_fields=[
            'status',
            'current_page',
            'updated_at'
        ]
    )

    return JsonResponse({
        'success': True,
        'session_id': session.id,
        'started_at': session.started_at.isoformat(),
        'start_page': session.start_page,
    })

@login_required
@require_POST
@transaction.atomic
def finish_reading(request, book_id):

    book = get_object_or_404(
        LibraryBook,
        id=book_id,
        user=request.user
    )

    session = ReadingSession.objects.filter(
        library_book=book,
        finished_at__isnull=True
    ).first()

    if session is None:

        return JsonResponse({
            'error': 'No active reading session.'
        }, status=400)

    try:

        end_page = int(
            request.POST.get('end_page')
        )

    except (ValueError, TypeError):

        return JsonResponse({
            'error': 'Invalid page number.'
        }, status=400)

    if not session.start_page <= end_page <= book.total_pages:

        return JsonResponse({
            'error': 'Invalid ending page.'
        }, status=400)

    session.finished_at = timezone.now()
    session.end_page = end_page

    session.save(
        update_fields=[
            'finished_at',
            'end_page'
        ]
    )

    book.current_page = end_page

    if end_page == book.total_pages:

        book.status = 'read'

    else:

        book.status = 'reading'

    book.save(
        update_fields=[
            'current_page',
            'status',
            'updated_at'
        ]
    )

    return JsonResponse({
        'success': True,
        'duration_seconds': session.duration_seconds,
        'pages_read': session.pages_read,
        'reading_speed': session.reading_speed,
        'current_page': book.current_page,
        'reading_progress': book.reading_progress,
        'status': book.status,
        'status_display': book.get_status_display(),
    })

@login_required
def reading_statistics(request, book_id):
    book = get_object_or_404(
        LibraryBook,
        id=book_id,
        user=request.user
    )

    sessions = ReadingSession.objects.filter(
        library_book=book,
        finished_at__isnull=False
    ).order_by('-started_at')

    total_seconds = 0
    total_pages_read = 0
    history = []

    for session in sessions:
        total_seconds += session.duration_seconds
        total_pages_read += session.pages_read

        history.append({
            'id': session.id,
            'started_at': session.started_at.isoformat(),
            'finished_at': session.finished_at.isoformat(),
            'start_page': session.start_page,
            'end_page': session.end_page,
            'duration_seconds': session.duration_seconds,
            'pages_read': session.pages_read,
            'reading_speed': session.reading_speed,
        })

    total_minutes = total_seconds / 60

    average_speed = (
        total_pages_read / total_minutes
        if total_minutes > 0 else 0
    )

    remaining_pages = max(
        0,
        book.total_pages - book.current_page
    )

    estimated_seconds = (
        0 if remaining_pages == 0
        else remaining_pages / average_speed * 60
        if average_speed > 0 else None
    )

    return JsonResponse({
        'book_id': book.id,
        'title': book.title,
        'total_seconds': round(total_seconds),
        'total_pages_read': total_pages_read,
        'average_speed': round(average_speed, 2),
        'average_pages_per_hour': round(average_speed * 60, 2),
        'total_sessions': len(history),
        'remaining_pages': remaining_pages,
        'estimated_seconds': (
            round(estimated_seconds)
            if estimated_seconds is not None else None
        ),
        'reading_progress': book.reading_progress,
        'history': history,
    })

@login_required
def library_statistics(request):
    books = LibraryBook.objects.filter(user=request.user)

    total_books = books.count()
    completed_books = books.filter(status='read').count()
    reading_books = books.filter(status='reading').count()
    want_books = books.filter(status='want').count()

    sessions = ReadingSession.objects.filter(
        library_book__user=request.user,
        finished_at__isnull=False
    )

    total_seconds = 0
    total_pages_read = 0
    total_sessions = 0

    for session in sessions.iterator():
        total_seconds += session.duration_seconds
        total_pages_read += session.pages_read
        total_sessions += 1

    total_minutes = total_seconds / 60
    average_speed = (
        total_pages_read / total_minutes
        if total_minutes > 0 else 0
    )

    genre_data = books.values('genre').annotate(
        count=Count('id')
    ).order_by('-count', 'genre')

    genre_names = dict(LibraryBook.GENRE_CHOICES)
    genres = []

    for item in genre_data:
        genres.append({
            'genre': genre_names.get(item['genre'], item['genre']),
            'symbol': LibraryBook.GENRE_SYMBOLS.get(item['genre'], '◈'),
            'count': item['count'],
            'percentage': round(item['count'] / total_books * 100, 1)
            if total_books else 0
        })

    def percentage(count):
        return round(count / total_books * 100, 1) if total_books else 0

    return JsonResponse({
        'total_books': total_books,
        'completed_books': completed_books,
        'reading_books': reading_books,
        'want_books': want_books,
        'total_seconds': round(total_seconds),
        'total_pages_read': total_pages_read,
        'total_sessions': total_sessions,
        'average_speed': round(average_speed, 2),
        'average_pages_per_hour': round(average_speed * 60, 2),
        'completed_percentage': percentage(completed_books),
        'reading_percentage': percentage(reading_books),
        'want_percentage': percentage(want_books),
        'genres': genres,
    })