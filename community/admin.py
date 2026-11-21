
from django.contrib import admin
from .models import Thread, ThreadReply


@admin.register(Thread)
class ThreadAdmin(admin.ModelAdmin):
    list_display = (
        'title',
        'author',
        'book',
        'contains_spoilers',
        'created_at',
    )

    list_filter = (
        'contains_spoilers',
        'created_at',
    )

    search_fields = (
        'title',
        'content',
        'author__username',
    )


@admin.register(ThreadReply)
class ThreadReplyAdmin(admin.ModelAdmin):
    list_display = (
        'thread',
        'author',
        'created_at',
    )

    search_fields = (
        'content',
        'author__username',
    )
