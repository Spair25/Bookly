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

    return JsonResponse({
        'id': book.id,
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