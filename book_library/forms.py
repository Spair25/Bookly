from django import forms
from .models import LibraryBook


class LibraryBookForm(forms.ModelForm):

    class Meta:
        model = LibraryBook

        fields = [
            'title',
            'author',
            'description',
            'publish_year',
            'genre',
            'total_pages',
            'status',
            'rating',
            'review',
            'spine_color',
        ]

        widgets = {
            'title': forms.TextInput(attrs={
                'placeholder': 'Search or enter book title',
                'autocomplete': 'off',
            }),

            'author': forms.TextInput(attrs={
                'placeholder': 'Author name',
            }),

            'description': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Book description',
            }),

            'publish_year': forms.NumberInput(attrs={
                'placeholder': 'Publication year',
                'min': 1,
            }),

            'total_pages': forms.NumberInput(attrs={
                'placeholder': 'Number of pages',
                'min': 1,
            }),

            'rating': forms.NumberInput(attrs={
                'min': 1,
                'max': 5,
                'placeholder': '1–5',
            }),

            'review': forms.Textarea(attrs={
                'rows': 4,
                'placeholder': 'Your thoughts about this book...',
            }),

            'spine_color': forms.TextInput(attrs={
                'type': 'color',
            }),
        }