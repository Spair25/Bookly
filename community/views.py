
from collections import defaultdict
import requests
from django.core.cache import cache

from django.shortcuts import render, redirect, get_object_or_404
from django.db.models import Q, Count
from django.contrib.auth.decorators import login_required
from django.http import HttpResponseForbidden, JsonResponse
from django.views.decorators.http import require_POST

from .models import Thread, ThreadReply
from .forms import ThreadForm, ThreadReplyForm
from books.models import Book
from books.services import get_book_details


def thread_list_view(request):
    query = request.GET.get('q', '').strip()

    threads = Thread.objects.select_related(
        'author', 'book'
    ).annotate(
        reply_count=Count('replies')
    )

    if query:
        threads = threads.filter(
            Q(title__icontains=query) |
            Q(content__icontains=query) |
            Q(book__title__icontains=query) |
            Q(author__username__icontains=query)
        )

    threads = threads.order_by('-created_at')

    return render(
        request,
        'community/thread_list.html',
        {
            'threads': threads,
            'query': query,
        }
    )


def get_or_create_community_book(open_library_id):
    if not open_library_id:
        return None

    if not open_library_id.startswith('/works/'):
        return None

    book = Book.objects.filter(
        open_library_id=open_library_id
    ).first()

    if book:
        return book

    book_data = get_book_details(open_library_id)

    if not book_data:
        return None

    title = book_data.get('title') or 'Unknown title'

    author = book_data.get('author') or 'Unknown author'

    if isinstance(author, list):
        author = ', '.join(author)

    year = book_data.get('first_publish_year')

    if not isinstance(year, int):
        year = None

    book, created = Book.objects.get_or_create(
        open_library_id=open_library_id,
        defaults={
            'title': str(title)[:255],
            'author': str(author)[:255],
            'first_publish_year': year,
        }
    )

    return book


@login_required(login_url='login')
def thread_create_view(request):
    if request.method == 'POST':
        form = ThreadForm(request.POST)

        if form.is_valid():
            thread = form.save(commit=False)
            thread.author = request.user

            open_library_id = request.POST.get(
                'open_library_id', ''
            ).strip()

            if open_library_id:
                book = get_or_create_community_book(
                    open_library_id
                )

                if book:
                    thread.book = book

            thread.save()

            return redirect('thread_detail', pk=thread.pk)

    else:
        form = ThreadForm()

    return render(
        request,
        'community/thread_create.html',
        {
            'form': form,
        }
    )



def thread_detail_view(request, pk):
    thread = get_object_or_404(
        Thread.objects.select_related('author', 'book'),
        pk=pk
    )

    selected_parent_id = None
    selected_parent_username = None

    # Create a new reply
    if request.method == 'POST':
        if not request.user.is_authenticated:
            return redirect('login')

        form = ThreadReplyForm(request.POST)

        parent_id = request.POST.get('parent_id', '').strip()
        parent = None

        if parent_id:
            parent = get_object_or_404(
                ThreadReply.objects.select_related('author'),
                pk=parent_id,
                thread=thread
            )

            selected_parent_id = parent.pk
            selected_parent_username = parent.author.username

        if form.is_valid():
            reply = form.save(commit=False)
            reply.thread = thread
            reply.author = request.user
            reply.parent = parent
            reply.save()

            return redirect('thread_detail', pk=thread.pk)

    else:
        form = ThreadReplyForm()

    # Load all replies
    all_replies = list(
        thread.replies.select_related(
            'author',
            'parent',
            'parent__author'
        ).prefetch_related('likes')
    )

    total_replies = len(all_replies)

    # Determine which replies the user has liked
    liked_reply_ids = set()

    if request.user.is_authenticated:
        liked_reply_ids = set(
            ThreadReply.objects.filter(
                thread=thread,
                likes=request.user
            ).values_list('pk', flat=True)
        )

    replies_by_id = {
        reply.pk: reply
        for reply in all_replies
    }

    for reply in all_replies:
        reply.is_liked = reply.pk in liked_reply_ids
        reply.likes_count = reply.likes.count()
        reply.display_children = []

    # Group nested replies under their root comments
    root_replies = []
    children_by_root = defaultdict(list)

    for reply in all_replies:
        if reply.parent_id is None:
            root_replies.append(reply)
            continue

        current = reply
        visited = set()

        while current.parent_id is not None:
            if current.pk in visited:
                break

            visited.add(current.pk)

            parent = replies_by_id.get(current.parent_id)

            if parent is None:
                break

            current = parent

        if current.parent_id is None and current.pk != reply.pk:
            children_by_root[current.pk].append(reply)
        else:
            root_replies.append(reply)

    for reply in root_replies:
        reply.display_children = children_by_root[reply.pk]

    return render(
        request,
        'community/thread_detail.html',
        {
            'thread': thread,
            'replies': root_replies,
            'total_replies': total_replies,
            'form': form,
            'selected_parent_id': selected_parent_id,
            'selected_parent_username': selected_parent_username,
        }
    )


@login_required(login_url='login')

@login_required(login_url='login')
def thread_edit_view(request, pk):
    thread = get_object_or_404(Thread, pk=pk)

    if thread.author != request.user and not request.user.is_staff:
        return HttpResponseForbidden(
            "You cannot edit this thread."
        )

    if request.method == 'POST':
        form = ThreadForm(request.POST, instance=thread)

        if form.is_valid():
            updated_thread = form.save(commit=False)

            open_library_id = request.POST.get(
                'open_library_id', ''
            ).strip()

            if open_library_id:
                book = get_or_create_community_book(
                    open_library_id
                )

                if book is None:
                    form.add_error(
                        'book',
                        'Could not load the selected book. Please try again.'
                    )
                else:
                    updated_thread.book = book

            if not form.errors:
                updated_thread.save()
                return redirect(
                    'thread_detail',
                    pk=updated_thread.pk
                )

    else:
        form = ThreadForm(instance=thread)

    return render(
        request,
        'community/thread_edit.html',
        {
            'form': form,
            'thread': thread,
        }
    )


@login_required(login_url='login')
def thread_delete_view(request, pk):
    thread = get_object_or_404(Thread, pk=pk)

    if thread.author != request.user and not request.user.is_staff:
        return HttpResponseForbidden(
            "You cannot delete this thread."
        )

    if request.method == 'POST':
        thread.delete()
        return redirect('thread_list')

    return render(
        request,
        'community/thread_delete.html',
        {
            'thread': thread,
        }
    )


@login_required(login_url='login')
def reply_edit_view(request, pk):
    reply = get_object_or_404(ThreadReply, pk=pk)

    if reply.author != request.user and not request.user.is_staff:
        return HttpResponseForbidden(
            "You cannot edit this reply."
        )

    if request.method == 'POST':
        form = ThreadReplyForm(request.POST, instance=reply)

        if form.is_valid():
            form.save()
            return redirect('thread_detail', pk=reply.thread.pk)
    else:
        form = ThreadReplyForm(instance=reply)

    return render(
        request,
        'community/reply_edit.html',
        {
            'form': form,
            'reply': reply,
        }
    )


@login_required(login_url='login')
def reply_delete_view(request, pk):
    reply = get_object_or_404(ThreadReply, pk=pk)

    if reply.author != request.user and not request.user.is_staff:
        return HttpResponseForbidden(
            "You cannot delete this reply."
        )

    if request.method == 'POST':
        thread_pk = reply.thread.pk
        reply.delete()

        return redirect('thread_detail', pk=thread_pk)

    return render(
        request,
        'community/reply_delete.html',
        {
            'reply': reply,
        }
    )


@login_required(login_url='login')
@require_POST
def reply_like_view(request, pk):
    reply = get_object_or_404(ThreadReply, pk=pk)

    if reply.likes.filter(pk=request.user.pk).exists():
        reply.likes.remove(request.user)
        liked = False
    else:
        reply.likes.add(request.user)
        liked = True

    return JsonResponse({
        'liked': liked,
        'likes_count': reply.likes.count(),
    })


def book_search_view(request):
    query = request.GET.get('q', '').strip()

    if len(query) < 2:
        return JsonResponse({'books': []})

    cache_key = f'community_book_search:{query.lower()}'
    cached_books = cache.get(cache_key)

    if cached_books is not None:
        return JsonResponse({'books': cached_books})

    try:
        response = requests.get(
            'https://openlibrary.org/search.json',
            params={
                'q': query,
                'limit': 8,
                'fields': (
                    'key,title,author_name,'
                    'first_publish_year,cover_i'
                ),
            },
            headers={
                'User-Agent': 'Bookly/0.1 (Book Discovery App)'
            },
            timeout=8
        )

        response.raise_for_status()
        data = response.json()

    except (requests.RequestException, ValueError):
        return JsonResponse(
            {'books': [], 'error': 'Book search is temporarily unavailable.'},
            status=503
        )

    books = []

    for item in data.get('docs', []):
        work_key = item.get('key', '')

        if not work_key.startswith('/works/'):
            continue

        cover_id = item.get('cover_i')

        books.append({
            'open_library_id': work_key,
            'title': item.get('title', 'Unknown title'),
            'author': ', '.join(
                item.get('author_name', [])[:3]
            ) or 'Unknown author',
            'year': item.get('first_publish_year'),
            'cover_url': (
                f'https://covers.openlibrary.org/b/id/{cover_id}-M.jpg'
                if cover_id else ''
            ),
        })

    cache.set(cache_key, books, 60 * 30)

    return JsonResponse({'books': books})
