import json
from datetime import date, datetime, time, timedelta

from django.http import JsonResponse
from django.utils import timezone as django_timezone
from django.utils.dateparse import parse_datetime
from django.utils.timezone import get_current_timezone, make_aware
from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.response import Response

from base.models import Habit, HabitLog, MoodLog, SleepLog

from .serializers import (DateQuerySerializer, EmptySerializer,
                          HabitSerializer, HabitUpdateSerializer,
                          MoodLogSerializer, SleepLogSerializer,
                          ToggleArchiveSerializer, ToggleHabitLogSerializer)

# --- Mood Log endpoints ---


class MoodLogCreateView(GenericAPIView):
    """
    Create or update mood log for authenticated user for a given day.
    Expects JSON: {"date": "YYYY-MM-DD", "mood": int}
    """

    serializer_class = MoodLogSerializer

    def post(self, request):
        # Try to find existing log for this date
        date_str = request.data.get("date")
        existing_log = None
        if date_str:
            try:
                mood_date = datetime.strptime(date_str, "%Y-%m-%d").date()
                existing_log = MoodLog.objects.filter(
                    user=request.user, date=mood_date
                ).first()
            except (ValueError, TypeError):
                pass

        # Remove 'id' from request data if present (frontend might send it)
        data = request.data.copy()
        data.pop("id", None)  # Remove id field if present to avoid conflicts

        # Use serializer for validation (partial=True for update)
        serializer = self.get_serializer(
            existing_log, data=data, partial=existing_log is not None
        )

        if serializer.is_valid():
            # Only set user on creation, not on update
            if existing_log is None:
                mood_log = serializer.save(user=request.user)
                created = True
            else:
                # For updates, don't pass user - it's already set
                mood_log = serializer.save()
                created = False
            return Response(
                {"mood": mood_log.mood, "created": created, "id": mood_log.id},
                status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
            )

        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


mood_log_create = MoodLogCreateView.as_view()


class MoodLogDeleteDayView(GenericAPIView):
    """
    Delete mood log for authenticated user for a given day.
    Expects ?date=YYYY-MM-DD in query params.
    """

    serializer_class = DateQuerySerializer

    def delete(self, request):
        date_str = request.GET.get("date")
        if not date_str:
            return Response(
                {"error": "Missing date"}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            mood_date = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return Response(
                {"error": "Invalid date format"}, status=status.HTTP_400_BAD_REQUEST
            )
        deleted, _ = MoodLog.objects.filter(user=request.user, date=mood_date).delete()
        return Response({"deleted": deleted}, status=status.HTTP_200_OK)


mood_log_delete_day = MoodLogDeleteDayView.as_view()


# --- Habit endpoints ---


class GetDataView(GenericAPIView):
    """Return all habits for authenticated user."""

    serializer_class = HabitSerializer

    def get(self, request):
        # Query habits for the current user
        habits = Habit.objects.filter(user=request.user)
        serializer = self.get_serializer(habits, many=True)
        return Response(serializer.data)


getData = GetDataView.as_view()


class AddHabitView(GenericAPIView):
    """Add a new habit for authenticated user."""

    serializer_class = HabitSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            # Associate habit with current user
            serializer.save(user=request.user)
            return Response(serializer.data, status=201)
        return Response(serializer.errors, status=400)


addHabit = AddHabitView.as_view()


class DeleteHabitView(GenericAPIView):
    """Delete a habit by primary key (only if owned by user)."""

    serializer_class = EmptySerializer

    def delete(self, request, pk):
        try:
            habit = Habit.objects.get(id=pk, user=request.user)
            habit.delete()
            return Response({"message": "Habit deleted successfully"}, status=204)
        except Habit.DoesNotExist:
            return Response({"error": "Habit not found"}, status=404)


deleteHabit = DeleteHabitView.as_view()


class UpdateHabitView(GenericAPIView):
    """Update habit name (only if owned by user)."""

    serializer_class = HabitUpdateSerializer

    def patch(self, request, pk):
        try:
            habit = Habit.objects.get(id=pk, user=request.user)
        except Habit.DoesNotExist:
            return Response({"error": "Habit not found"}, status=404)

        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        habit.name = serializer.validated_data["name"]
        habit.save()
        return Response({"message": "Habit updated successfully"}, status=200)


updateHabit = UpdateHabitView.as_view()


class ToggleArchiveView(GenericAPIView):
    """Toggle habit archived status (only if owned by user)."""

    serializer_class = ToggleArchiveSerializer

    def patch(self, request, id):
        try:
            habit = Habit.objects.get(id=id, user=request.user)
        except Habit.DoesNotExist:
            return Response({"error": "Habit not found"}, status=404)
        habit.archived = not habit.archived
        habit.save()
        return Response({"archived": habit.archived}, status=200)


toggle_archive = ToggleArchiveView.as_view()


class ToggleHabitLogView(GenericAPIView):
    """
    Toggle habit log for a given habit and date.
    If log exists, remove it. Otherwise, create it.
    Only works with user's own habits.
    """

    serializer_class = ToggleHabitLogSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        habit_id = serializer.validated_data["habit_id"]
        date_str = serializer.validated_data["date"]

        try:
            try:
                log_date = date.fromisoformat(date_str)
            except ValueError:
                log_date = datetime.strptime(date_str, "%B %d, %Y").date()
        except Exception as e:
            return Response({"error": f"Invalid date format: {e}"}, status=400)

        try:
            habit = Habit.objects.get(id=habit_id, user=request.user)
        except Habit.DoesNotExist:
            return Response({"error": "Habit not found"}, status=404)

        log, created = HabitLog.objects.get_or_create(habit=habit, date=log_date)
        if not created:
            log.delete()
            return Response({"message": "Log removed"}, status=204)
        else:
            log.completed = True
            log.save()
            return Response({"message": "Log created"}, status=201)


toggle_habit_log = ToggleHabitLogView.as_view()


# --- SleepLog endpoints ---


class GetSleepLogsView(GenericAPIView):
    """
    GET: Return all sleep logs for authenticated user (newest first).
    POST: Add a new sleep log for authenticated user.
    """

    serializer_class = SleepLogSerializer

    def get(self, request):
        sleep_logs = SleepLog.objects.filter(user=request.user).order_by("-end")
        serializer = self.get_serializer(sleep_logs, many=True)
        return Response(serializer.data)

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        if serializer.is_valid():
            # Associate sleep log with current user
            serializer.save(user=request.user)
            return Response(serializer.data, status=status.HTTP_201_CREATED)
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


get_sleep_logs = GetSleepLogsView.as_view()


class SleepLogCreateView(GenericAPIView):
    """
    Create a new sleep log for authenticated user. Deletes previous log for the same night period.
    Uses serializer for proper validation and timezone handling.
    """

    serializer_class = SleepLogSerializer

    def post(self, request):
        # Use request.data directly (DRF already parses JSON)
        data = request.data

        # Parse ISO datetime strings
        start_str = data.get("start")
        end_str = data.get("end")

        if not start_str or not end_str:
            import logging

            logger = logging.getLogger(__name__)
            logger.error(f"Missing start/end: data={data}")
            return Response(
                {"error": "Missing start or end time"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        start = parse_datetime(start_str)
        end = parse_datetime(end_str)

        if not start or not end:
            import logging

            logger = logging.getLogger(__name__)
            logger.error(f"Invalid datetime: start_str={start_str}, end_str={end_str}")
            return Response(
                {"error": "Invalid datetime format"}, status=status.HTTP_400_BAD_REQUEST
            )

        # Make timezone-aware if not already
        if start.tzinfo is None:
            start = make_aware(start)
        if end.tzinfo is None:
            end = make_aware(end)

        # Delete any existing sleep logs that overlap with this time range
        # This ensures we replace old logs instead of getting overlap errors
        deleted_count = SleepLog.objects.filter(
            user=request.user,
            start__lt=end,  # Existing log starts before new log ends
            end__gt=start,  # Existing log ends after new log starts
        ).delete()[0]

        if deleted_count > 0:
            import logging

            logger = logging.getLogger(__name__)
            logger.info(
                f"Deleted {deleted_count} overlapping sleep log(s) for user {request.user.username}"
            )

        # Use serializer for validation
        serializer = self.get_serializer(data={"start": start, "end": end})
        if serializer.is_valid():
            log = serializer.save(user=request.user)
            duration = (end - start).total_seconds() / 3600
            return Response(
                {"id": log.id, "duration": duration}, status=status.HTTP_201_CREATED
            )

        # Log validation errors
        import logging

        logger = logging.getLogger(__name__)
        logger.error(
            f"Sleep validation failed: {serializer.errors}, start={start}, end={end}"
        )
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


sleep_log_create = SleepLogCreateView.as_view()


class SleepLogDeleteDayView(GenericAPIView):
    """
    Delete all sleep logs for authenticated user for a given day.
    Expects ?date=YYYY-MM-DD in query params.
    """

    serializer_class = DateQuerySerializer

    def delete(self, request):
        date_str = request.GET.get("date")
        if not date_str:
            return Response(
                {"error": "Missing date"}, status=status.HTTP_400_BAD_REQUEST
            )
        try:
            day = datetime.strptime(date_str, "%Y-%m-%d").date()
        except ValueError:
            return Response(
                {"error": "Invalid date"}, status=status.HTTP_400_BAD_REQUEST
            )
        night_start = make_aware(
            datetime.combine(day - timedelta(days=1), time(20, 0)),
            get_current_timezone(),
        )
        night_end = night_start + timedelta(hours=16)
        deleted, _ = SleepLog.objects.filter(
            user=request.user, start__lt=night_end, end__gt=night_start
        ).delete()
        return Response({"deleted": deleted}, status=status.HTTP_200_OK)


sleep_log_delete_day = SleepLogDeleteDayView.as_view()
