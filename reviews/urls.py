from django.urls import path
from . import views

urlpatterns = [
    path('book/<int:book_id>/', views.book_reviews_view, name='book_reviews'),
    path('book/<int:book_id>/write/', views.review_create_view, name='review_create'),
    path('book/<int:book_id>/load-more/', views.load_more_reviews, name='load_more_reviews'),
    path('<int:review_id>/delete/', views.review_delete_view, name='review_delete'),
    path('<int:review_id>/like/', views.review_like_view, name='review_like'),
    path('<int:review_id>/reply/', views.review_reply_view, name='review_reply'),
    path('reply/<int:reply_id>/delete/', views.review_reply_delete_view, name='review_reply_delete'),
]