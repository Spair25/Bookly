
from django import forms

from .models import Thread, ThreadReply
from books.models import Book


class ThreadForm(forms.ModelForm):

    book = forms.ModelChoiceField(
        queryset=Book.objects.all(),
        required=False,
        label='Related Book (optional)',
        widget=forms.HiddenInput()
    )

    class Meta:
        model = Thread

        fields = [
            'title',
            'content',
            'book',
            'contains_spoilers',
        ]

        labels = {
            'title': 'Thread Title',
            'content': 'Description',
            'contains_spoilers': 'Contains Spoilers',
        }

        widgets = {
            'title': forms.TextInput(attrs={
                'placeholder': 'e.g. A Good Girl’s Guide to Murder — Chapter 5',
                'maxlength': 200,
            }),

            'content': forms.Textarea(attrs={
                'placeholder': 'What would you like to discuss?',
                'rows': 6,
            }),

            'contains_spoilers': forms.CheckboxInput(),
        }


class ThreadReplyForm(forms.ModelForm):

    class Meta:
        model = ThreadReply

        fields = ['content']

        labels = {
            'content': 'Your Reply',
        }

        widgets = {
            'content': forms.Textarea(attrs={
                'placeholder': 'Share your thoughts...',
                'rows': 4,
            }),
        }
