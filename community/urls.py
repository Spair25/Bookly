
from django.urls import path
from . import views

urlpatterns = [
    path('', views.thread_list_view, name='thread_list'),
    path('new/', views.thread_create_view, name='thread_create'),
    path('books/search/', views.book_search_view, name='community_book_search'),

    path('<int:pk>/', views.thread_detail_view, name='thread_detail'),

    path('<int:pk>/edit/', views.thread_edit_view, name='thread_edit'),
    path('<int:pk>/delete/', views.thread_delete_view, name='thread_delete'),
    path('replies/<int:pk>/like/', views.reply_like_view, name='reply_like'),

    path('replies/<int:pk>/edit/', views.reply_edit_view, name='reply_edit'),
    path('replies/<int:pk>/delete/', views.reply_delete_view, name='reply_delete'),
]
