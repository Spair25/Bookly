from django import forms
from .models import Review, ReviewReply

class ReviewForm(forms.ModelForm):
    class Meta:
        model = Review
        fields = ['rating', 'content', 'is_spoiler']
        widgets = {
            'rating': forms.RadioSelect(
                choices=[(i, str(i)) for i in range(1, 6)]
            ),
            'content': forms.Textarea(attrs={
                'placeholder': 'Share your thoughts about this book...',
                'rows': 5,
                'maxlength': 5000,
                'class': 'review-textarea'
            }),
            'is_spoiler': forms.CheckboxInput(attrs={
                'class': 'review-spoiler-checkbox'
            })
        }
        labels = {
            'rating': 'Your Rating',
            'content': 'Your Review',
            'is_spoiler': 'This review contains spoilers'
        }

    def clean_content(self):
        return self.cleaned_data['content'].strip()

class ReviewReplyForm(forms.ModelForm):
    class Meta:
        model = ReviewReply
        fields = ['content']
        widgets = {
            'content': forms.Textarea(attrs={
                'placeholder': 'Write a reply...',
                'rows': 3,
                'maxlength': 2000,
                'class': 'review-reply-textarea'
            })
        }
        labels = {
            'content': 'Your Reply'
        }

    def clean_content(self):
        content = self.cleaned_data['content'].strip()
        if not content:
            raise forms.ValidationError('Reply cannot be empty.')
        return content