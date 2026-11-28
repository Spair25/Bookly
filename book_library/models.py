from django.db import models
from django.conf import settings
from django.core.validators import (
    MinValueValidator,
    MaxValueValidator,
    RegexValidator
)
from django.utils import timezone
from books.models import Book


class LibraryBook(models.Model):

    STATUS_CHOICES = [
        ('want', 'Want to Read'),
        ('reading', 'Currently Reading'),
        ('read', 'Read'),
    ]

    GENRE_CHOICES = [
        ('fantasy', 'Fantasy'),
        ('science_fiction', 'Science Fiction'),
        ('detective', 'Detective'),
        ('romance', 'Romance'),
        ('horror', 'Horror'),
        ('historical', 'Historical'),
        ('adventure', 'Adventure'),
        ('thriller', 'Thriller'),
        ('drama', 'Drama'),
        ('psychology', 'Psychology'),
        ('non_fiction', 'Non-fiction'),
        ('classic', 'Classic'),
        ('other', 'Other'),
    ]

    GENRE_SYMBOLS = {
        'fantasy': '✦',
        'science_fiction': '✧',
        'detective': '⌕',
        'romance': '♥',
        'horror': '☾',
        'historical': '♜',
        'adventure': '⚔',
        'thriller': '⚡',
        'drama': '♠',
        'psychology': 'Ψ',
        'non_fiction': '✎',
        'classic': '❦',
        'other': '◈',
    }

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='library_books'
    )

    book = models.ForeignKey(
        Book,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='library_entries'
    )

    title = models.CharField(max_length=255)

    author = models.CharField(max_length=255)

    description = models.TextField(blank=True)

    publish_year = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    genre = models.CharField(
        max_length=30,
        choices=GENRE_CHOICES
    )

    total_pages = models.PositiveIntegerField(
        validators=[MinValueValidator(1)]
    )

    current_page = models.PositiveIntegerField(
        default=0
    )

    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='want'
    )

    rating = models.PositiveSmallIntegerField(
        null=True,
        blank=True,
        validators=[
            MinValueValidator(1),
            MaxValueValidator(5)
        ]
    )

    review = models.TextField(blank=True)

    spine_color = models.CharField(
        max_length=7,
        default='#69458B',
        validators=[
            RegexValidator(r'^#[0-9A-Fa-f]{6}$')
        ]
    )

    cover_url = models.URLField(
        max_length=500,
        blank=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ['created_at', 'id']

    @property
    def genre_symbol(self):
        return self.GENRE_SYMBOLS.get(
            self.genre, '◈'
        )

    @property
    def reading_progress(self):
        if self.status == 'read':
            return 100

        if self.total_pages == 0:
            return 0

        return min(
            100,
            round(
                self.current_page / self.total_pages * 100,
                1
            )
        )

    def __str__(self):
        return f"{self.title} — {self.user.username}"


class ReadingSession(models.Model):

    library_book = models.ForeignKey(
        LibraryBook,
        on_delete=models.CASCADE,
        related_name='reading_sessions'
    )

    started_at = models.DateTimeField(
        default=timezone.now
    )

    finished_at = models.DateTimeField(
        null=True,
        blank=True
    )

    start_page = models.PositiveIntegerField(
        default=0
    )

    end_page = models.PositiveIntegerField(
        null=True,
        blank=True
    )

    class Meta:
        ordering = ['-started_at']

        constraints = [
            models.UniqueConstraint(
                fields=['library_book'],
                condition=models.Q(finished_at__isnull=True),
                name='unique_active_book_session'
            )
        ]

    @property
    def duration_seconds(self):
        if self.finished_at is None:
            return 0

        return max(
            0,
            (self.finished_at - self.started_at).total_seconds()
        )

    @property
    def pages_read(self):
        if self.end_page is None:
            return 0

        return max(
            0,
            self.end_page - self.start_page
        )

    @property
    def reading_speed(self):
        minutes = self.duration_seconds / 60

        if minutes <= 0:
            return 0

        return round(
            self.pages_read / minutes,
            2
        )

    def __str__(self):
        return f"{self.library_book.title} — {self.started_at}"