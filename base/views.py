import calendar
import json
from datetime import date, datetime, timedelta

from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from base.models import Habit, HabitLog, MoodLog, SleepLog
from base.services import SleepService
from base.utils import get_today, parse_date_param, return_motto


def homepage(request):
    """
    Public homepage - shows welcome message with login/register options.
    If user is already logged in, redirect to their habits tracker.
    """
    # Redirect authenticated users to their habits
    if request.user.is_authenticated:
        return redirect("tracker", section="habits", period="week")

    return render(request, "index.html", {})


@login_required
def edit_habits(request):
    """
    Edit habits page - only show user's own habits.
    Requires authentication.
    """
    habits = Habit.objects.filter(user=request.user, archived=False)
    return render(
        request,
        "edit_habits.html",
        {
            "habits": habits,
        },
    )


# Habits tracking views


@login_required
def track_habits(request, view_mode="week"):
    """
    Track habits for authenticated user only.
    Shows habits in day/week/month views.
    """
    habits = Habit.objects.filter(user=request.user, archived=False)

    # Get start date from GET params or use today (timezone-aware)
    start_date = parse_date_param(request.GET.get("start_date"))

    if view_mode == "day":
        days = [start_date]
        template_name = "tracker_day.html"
        prev_start = start_date - timedelta(days=1)
        next_start = start_date + timedelta(days=1)
    elif view_mode == "month":
        start_of_month = start_date.replace(day=1)
        _, last_day = calendar.monthrange(start_of_month.year, start_of_month.month)
        days = [start_of_month + timedelta(days=i) for i in range(last_day)]
        template_name = "tracker_month.html"
        prev_month = (start_of_month - timedelta(days=1)).replace(day=1)
        if start_of_month.month == 12:
            next_month = start_of_month.replace(
                year=start_of_month.year + 1, month=1, day=1
            )
        else:
            next_month = start_of_month.replace(month=start_of_month.month + 1, day=1)
        prev_start = prev_month
        next_start = next_month
    else:  # week
        start_of_week = start_date - timedelta(days=start_date.weekday())
        days = [start_of_week + timedelta(days=i) for i in range(7)]
        template_name = "tracker_week.html"
        prev_start = start_of_week - timedelta(days=7)
        next_start = start_of_week + timedelta(days=7)

    # Optimize: use select_related to avoid N+1 query on log.habit FK
    habit_logs = HabitLog.objects.filter(date__in=days, completed=True).select_related(
        "habit"
    )
    log_dict = {
        f"{log.habit.id}-{log.date.isoformat()}": log.completed for log in habit_logs
    }

    context = {
        "habits": habits,
        "days": days,
        "active_view": view_mode,
        "motto": return_motto(),
        "log_dict_json": json.dumps(log_dict),
        "start_date": start_date,
        "prev_start": prev_start,
        "next_start": next_start,
        "active_section": "habits",
        "active_period": view_mode,
    }

    return render(request, template_name, context)


# Sleep tracking views
# Initialize sleep service (singleton pattern)
sleep_service = SleepService()


@login_required
def sleep_tracker(request):
    """
    Track sleep for authenticated user only - day view.
    Shows the night starting at 18:00 the day before and labeled as the wake-up day.
    """
    motto = "Track your sleep"

    # Get display date (timezone-aware)
    display_date = parse_date_param(request.GET.get("start_date"))

    # Get sleep summary using service
    summary = sleep_service.get_day_summary(request.user, display_date)

    # Check if there's a sleep log for this day
    has_log = summary.total_sleep.total_seconds() > 0

    context = {
        "motto": motto,
        "has_log": has_log,
        "sleep_time_str": summary.sleep_time_str,
        "current_date": display_date.strftime("%d %b %Y"),  # Show the wake-up date
        "days": [display_date],  # Show wake-up date for consistency
        "prev_start": (display_date - timedelta(days=1)),
        "next_start": (display_date + timedelta(days=1)),
        "active_section": "sleep",
        "active_period": "day",
    }

    return render(request, "sleep_day.html", context)


@login_required
def sleep_tracker_week(request):
    """
    Track sleep for authenticated user only - week view.
    Shows nights labeled by wake-up date.
    """
    motto = "Track your sleep"

    # Get base date (timezone-aware)
    base_date = parse_date_param(request.GET.get("week"))

    # Get week summary using service
    summary = sleep_service.get_week_summary(request.user, base_date)

    week_days = summary.days
    zipped_days = list(zip(week_days, summary.daily_summaries))
    week_start = week_days[0]
    week_range_str = f"{week_start.strftime('%d %b')} – {(week_start + timedelta(days=6)).strftime('%d %b %Y')}"

    context = {
        "motto": motto,
        "zipped_days": zipped_days,
        "days": week_days,
        "prev_start": week_start - timedelta(days=7),
        "next_start": week_start + timedelta(days=7),
        "week_range": week_range_str,
        "active_section": "sleep",
        "active_period": "week",
    }

    return render(request, "sleep_week.html", context)


@login_required
def sleep_tracker_month(request):
    """
    Track sleep for authenticated user only - month view.
    Shows nights labeled by wake-up date.
    """

    # Get base date (timezone-aware) - parse month format
    date_str = request.GET.get("month")
    if date_str:
        try:
            base_date = datetime.strptime(date_str, "%Y-%m").date()
        except (ValueError, TypeError):
            base_date = get_today()
    else:
        base_date = get_today()

    # Get month summary using service
    summary = sleep_service.get_month_summary(
        request.user, base_date.year, base_date.month
    )

    all_days = summary.days

    zipped_days = list(zip(all_days, summary.daily_summaries))

    prev_month = (base_date.replace(day=1) - timedelta(days=1)).replace(day=1)
    next_month = (base_date.replace(day=28) + timedelta(days=4)).replace(day=1)

    context = {
        "zipped_days": zipped_days,
        "month_name": base_date.strftime("%B %Y"),
        "prev_month": prev_month.strftime("%Y-%m"),
        "next_month": next_month.strftime("%Y-%m"),
        "active_section": "sleep",
        "active_period": "month",
    }

    return render(request, "sleep_month.html", context)


# Mood tracking views


@login_required
def mood_tracker_day(request):
    """
    Track mood for authenticated user only - day view.
    """
    # Get base date (timezone-aware)
    base_date = parse_date_param(request.GET.get("start_date"))

    mood_log = MoodLog.objects.filter(user=request.user, date=base_date).first()
    mood_value = mood_log.mood if mood_log else None
    context = {
        "active_section": "mood",
        "active_period": "day",
        "current_date": base_date.strftime("%d %b %Y"),
        "day_obj": base_date,
        "prev_date": (base_date - timedelta(days=1)).strftime("%Y-%m-%d"),
        "next_date": (base_date + timedelta(days=1)).strftime("%Y-%m-%d"),
        "mood_log": mood_log,
        "mood_value": mood_value,
        "mood_range": range(1, 11),
    }
    return render(request, "mood_day.html", context)


@login_required
def mood_tracker_week(request):
    """
    Track mood for authenticated user only - week view.
    """
    # Get base date (timezone-aware)
    base_date = parse_date_param(request.GET.get("week"))

    week_start = base_date - timedelta(days=base_date.weekday())
    week_days = [week_start + timedelta(days=i) for i in range(7)]
    # Optimize: select_related to avoid N+1 if template accesses log.user
    mood_logs = {
        log.date: log
        for log in MoodLog.objects.filter(
            user=request.user, date__in=week_days
        ).select_related("user")
    }
    zipped_days_moods = [(day, mood_logs.get(day)) for day in week_days]

    context = {
        "active_section": "mood",
        "active_period": "week",
        "week_days": week_days,
        "zipped_days_moods": zipped_days_moods,
        "prev_week": (week_start - timedelta(days=7)).strftime("%Y-%m-%d"),
        "next_week": (week_start + timedelta(days=7)).strftime("%Y-%m-%d"),
        "week_range": f"{week_start.strftime('%d %b')} – {(week_start + timedelta(days=6)).strftime('%d %b %Y')}",
    }
    return render(request, "mood_week.html", context)


@login_required
def mood_tracker_month(request):
    """
    Track mood for authenticated user only - month view.
    """
    # Get base date (timezone-aware) - parse month format
    date_str = request.GET.get("month")
    if date_str:
        try:
            base_date = datetime.strptime(date_str, "%Y-%m").date()
        except (ValueError, TypeError):
            base_date = get_today()
    else:
        base_date = get_today()

    year = base_date.year
    month = base_date.month
    num_days = calendar.monthrange(year, month)[1]
    all_days = [date(year, month, day) for day in range(1, num_days + 1)]
    mood_logs = {
        log.date: log
        for log in MoodLog.objects.filter(
            user=request.user,
            date__year=year,
            date__month=month,
        )
    }
    zipped_days_moods = [(day, mood_logs.get(day)) for day in all_days]

    # Calculate empty slots before the first day of the month (Monday=0, Sunday=6)
    # For display, Monday is column 0, so weekday() is correct
    first_day_weekday = all_days[0].weekday()  # Monday=0, Sunday=6
    month_start_empty_slots = first_day_weekday

    context = {
        "active_section": "mood",
        "active_period": "month",
        "month_name": base_date.strftime("%B %Y"),
        "zipped_days_moods": zipped_days_moods,
        "prev_month": (base_date.replace(day=1) - timedelta(days=1)).strftime("%Y-%m"),
        "next_month": (base_date.replace(day=28) + timedelta(days=4)).strftime("%Y-%m"),
        "weekday_names": ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"],
        "month_start_empty_slots": month_start_empty_slots,
    }
    return render(request, "mood_month.html", context)


# Unified tracker view


@login_required
def tracker(request, section, period):
    """
    Unified tracker view - routes to appropriate tracker based on section and period.
    Requires authentication.
    """
    context = {
        "active_section": section,
        "active_period": period,
    }

    if section == "habits":
        return track_habits(request, view_mode=period)
    elif section == "sleep":
        if period == "day":
            return sleep_tracker(request)
        elif period == "week":
            return sleep_tracker_week(request)
        elif period == "month":
            return sleep_tracker_month(request)
    elif section == "mood":
        if period == "day":
            return mood_tracker_day(request)
        elif period == "week":
            return mood_tracker_week(request)
        elif period == "month":
            return mood_tracker_month(request)

    return homepage(request)


def privacy_policy(request):
    """Privacy Policy page - publicly accessible"""
    return render(request, "privacy_policy.html", {})


def terms_of_service(request):
    """Terms of Service page - publicly accessible"""
    return render(request, "terms.html", {})


@login_required
def dashboard_home(request):
    """
    Dashboard home page for authenticated users.
    Shows welcome message and quick navigation to main sections.
    """
    # Get user's habit count for context
    habit_count = Habit.objects.filter(user=request.user, archived=False).count()

    # Get today's date
    today = get_today()

    # Last 7 days range for charts (including today)
    end_date = today
    start_date = today - timedelta(days=6)
    week_dates = [start_date + timedelta(days=i) for i in range(7)]

    # Sleep data: total hours per day
    sleep_logs = SleepLog.objects.filter(
        user=request.user, start__date__range=(start_date, end_date)
    )
    sleep_map = {d: 0 for d in week_dates}
    for log in sleep_logs:
        log_date = log.start.date()
        if log_date in sleep_map:
            sleep_map[log_date] += round(log.duration.total_seconds() / 3600, 2)
    sleep_series = [round(sleep_map[d], 1) for d in week_dates]

    # Mood data: score per day (0-10)
    mood_logs = MoodLog.objects.filter(
        user=request.user, date__range=(start_date, end_date)
    )
    mood_map = {log.date: log.mood for log in mood_logs}
    mood_series = [mood_map.get(d) for d in week_dates]

    # Labels for charts
    chart_labels = [d.strftime("%a %d") for d in week_dates]

    return render(
        request,
        "home.html",
        {
            "habit_count": habit_count,
            "today": today,
            "chart_labels": json.dumps(chart_labels),
            "sleep_series": json.dumps(sleep_series),
            "mood_series": json.dumps(mood_series),
        },
    )


@login_required
def settings_view(request):
    """
    User settings page - for authenticated users only.
    Shows account settings and danger zone for account deletion.
    Note: background_image and button_gradient now provided by context processor.
    """
    # Context processor provides background_image and button_gradient automatically
    return render(request, "settings.html")


@login_required
def settings_appearance_view(request):
    """
    Appearance settings page - background theme selection.
    Allows users to choose fixed theme or daily rotation.
    """
    from base.models import UserAppearance
    from base.utils import THEME_CONFIG

    appearance = UserAppearance.get_or_create_for_user(request.user)

    if request.method == "POST":
        mode = request.POST.get("mode", "fixed")
        theme_key = request.POST.get("theme_key", "green")

        # Validate mode
        if mode not in ["fixed", "daily"]:
            mode = "fixed"

        # Validate theme key
        if theme_key not in THEME_CONFIG:
            theme_key = "slate"

        # Update preferences
        appearance.background_mode = mode
        appearance.background_key = theme_key
        appearance.save()

        # Redirect to refresh page with new theme
        return redirect("settings_appearance")

    # GET request - show form
    return render(
        request,
        "settings_appearance.html",
        {
            "appearance": appearance,
        },
    )


@login_required
def delete_account_view(request):
    """
    Delete account confirmation page - requires POST with confirmation.
    Requires user to type "DELETE" to confirm account deletion.
    Note: background_image and button_gradient now provided by context processor.
    """
    if request.method == "GET":
        return render(request, "settings_delete_confirm.html")

    if request.method == "POST":
        confirmation_text = request.POST.get("confirm_delete", "").strip()

        # Verify that user typed "DELETE"
        if confirmation_text != "DELETE":
            return render(
                request,
                "settings_delete_confirm.html",
                {
                    "error": 'Please type "DELETE" to confirm account deletion.',
                },
            )

        # Get user to delete
        user = request.user
        user_email = user.email

        # Delete the user (cascades to Habit, HabitLog, SleepLog, MoodLog, UserAppearance)
        user.delete()

        # Logout user (session cleanup)
        logout(request)

        # Redirect to home page
        return redirect("home")
