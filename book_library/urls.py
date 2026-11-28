from django.urls import path
from . import views

urlpatterns = [
    path('', views.library_view, name='my_library'),
    path('books/search/', views.library_book_search, name='library_book_search'),
    path('books/details/', views.library_book_details, name='library_book_details'),
    path('book/<int:book_id>/', views.library_book_info, name='library_book_info'),
    path(
    'book/<int:book_id>/edit/',
    views.library_book_edit,
    name='library_book_edit'
    ),

    path(
        'book/<int:book_id>/delete/',
        views.library_book_delete,
        name='library_book_delete'
    ),
]