from django.contrib import admin

from .models import Habit, HabitLog, MoodLog, SleepLog

# Register your models here.


@admin.register(Habit)
class HabitAdmin(admin.ModelAdmin):
    list_display = ["name", "user", "created_at", "archived"]
    list_filter = ["archived", "created_at"]
    search_fields = ["name", "user__username"]
    readonly_fields = ["created_at"]


@admin.register(HabitLog)
class HabitLogAdmin(admin.ModelAdmin):
    list_display = ["habit", "date", "completed"]
    list_filter = ["completed", "date"]
    search_fields = ["habit__name", "habit__user__username"]
    date_hierarchy = "date"


@admin.register(SleepLog)
class SleepLogAdmin(admin.ModelAdmin):
    list_display = ["user", "start", "end", "duration"]
    list_filter = ["start", "end"]
    search_fields = ["user__username"]
    date_hierarchy = "start"

    def duration(self, obj):
        """Display duration as human-readable"""
        return obj.duration

    duration.short_description = "Duration"


@admin.register(MoodLog)
class MoodLogAdmin(admin.ModelAdmin):
    list_display = ["user", "date", "mood"]
    list_filter = ["mood", "date"]
    search_fields = ["user__username"]
    date_hierarchy = "date"


# Note: LogEntry from auditlog is automatically registered by the auditlog app
# You can view audit logs in the admin panel under "Audit Log" section
