from django.urls import path
from . import views

urlpatterns = [
    path('', views.library_view, name='my_library'),
    path('statistics/', views.library_statistics, name='library_statistics'),
    path('books/search/', views.library_book_search, name='library_book_search'),
    path('books/details/', views.library_book_details, name='library_book_details'),
    path('book/<int:book_id>/', views.library_book_info, name='library_book_info'),
    path('book/<int:book_id>/edit/', views.library_book_edit, name='library_book_edit'),
    path('book/<int:book_id>/delete/', views.library_book_delete, name='library_book_delete'),
    path('book/<int:book_id>/reading/start/', views.start_reading, name='start_reading'),
    path('book/<int:book_id>/reading/finish/', views.finish_reading, name='finish_reading'),
    path('book/<int:book_id>/statistics/', views.reading_statistics, name='reading_statistics'),
]