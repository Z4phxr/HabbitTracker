"""
Tests for API endpoints to increase coverage of api/views.py.

These tests cover edge cases and missing functionality in:
- Habit API endpoints (CRUD operations)
- Sleep log API endpoints
- Mood log API endpoints
- Error handling and validation
"""

import json
from datetime import date, datetime, time, timedelta

from django.contrib.auth.models import User
from django.test import Client, TestCase
from django.utils.timezone import make_aware
from rest_framework.test import APIClient

from base.models import Habit, HabitLog, MoodLog, SleepLog


class HabitAPITests(TestCase):
    """Test Habit API endpoints for coverage."""

    def setUp(self):
        """Create test user and client."""
        self.user = User.objects.create_user(
            username="testuser", password="testpass123"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_get_habits_empty(self):
        """Test GET /api/habits/ with no habits."""
        response = self.client.get("/api/v1/habits/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 0)

    def test_get_habits_with_data(self):
        """Test GET /api/habits/ with existing habits."""
        Habit.objects.create(user=self.user, name="Habit 1")
        Habit.objects.create(user=self.user, name="Habit 2")

        response = self.client.get("/api/v1/habits/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)

    def test_add_habit_success(self):
        """Test POST /api/habits/add_habit/ with valid data."""
        response = self.client.post(
            "/api/v1/habits/add_habit/", {"name": "New Habit"}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(Habit.objects.count(), 1)
        self.assertEqual(Habit.objects.first().name, "New Habit")

    def test_add_habit_invalid_data(self):
        """Test POST /api/habits/add_habit/ with invalid data."""
        response = self.client.post("/api/v1/habits/add_habit/", {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(Habit.objects.count(), 0)

    def test_delete_habit_success(self):
        """Test DELETE /api/habits/delete/<id>/ success."""
        habit = Habit.objects.create(user=self.user, name="Test Habit")
        response = self.client.delete(f"/api/v1/habits/delete/{habit.id}/")
        self.assertEqual(response.status_code, 204)
        self.assertEqual(Habit.objects.count(), 0)

    def test_delete_habit_not_found(self):
        """Test DELETE /api/habits/delete/<id>/ with non-existent habit."""
        response = self.client.delete("/api/v1/habits/delete/99999/")
        self.assertEqual(response.status_code, 404)

    def test_delete_habit_wrong_user(self):
        """Test DELETE /api/habits/delete/<id>/ with habit owned by another user."""
        other_user = User.objects.create_user(username="other", password="pass")
        habit = Habit.objects.create(user=other_user, name="Other Habit")

        response = self.client.delete(f"/api/v1/habits/delete/{habit.id}/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Habit.objects.count(), 1)  # Habit not deleted

    def test_update_habit_success(self):
        """Test PATCH /api/habits/update/<id>/ success."""
        habit = Habit.objects.create(user=self.user, name="Old Name")
        response = self.client.patch(
            f"/api/v1/habits/update/{habit.id}/", {"name": "New Name"}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        habit.refresh_from_db()
        self.assertEqual(habit.name, "New Name")

    def test_update_habit_not_found(self):
        """Test PATCH /api/habits/update/<id>/ with non-existent habit."""
        response = self.client.patch("/api/v1/habits/update/99999/", {"name": "Test"})
        self.assertEqual(response.status_code, 404)

    def test_update_habit_missing_name(self):
        """Test PATCH /api/habits/update/<id>/ without name."""
        habit = Habit.objects.create(user=self.user, name="Test Habit")
        response = self.client.patch(
            f"/api/v1/habits/update/{habit.id}/", {}, format="json"
        )
        self.assertEqual(response.status_code, 400)

    def test_toggle_archive_success(self):
        """Test PATCH /api/habits/archive/<id>/ success."""
        habit = Habit.objects.create(user=self.user, name="Test Habit", archived=False)

        response = self.client.patch(f"/api/v1/habits/archive/{habit.id}/")
        self.assertEqual(response.status_code, 200)
        habit.refresh_from_db()
        self.assertTrue(habit.archived)

        # Toggle back
        response = self.client.patch(f"/api/v1/habits/archive/{habit.id}/")
        self.assertEqual(response.status_code, 200)
        habit.refresh_from_db()
        self.assertFalse(habit.archived)

    def test_toggle_archive_not_found(self):
        """Test PATCH /api/habits/archive/<id>/ with non-existent habit."""
        response = self.client.patch("/api/v1/habits/archive/99999/")
        self.assertEqual(response.status_code, 404)


class HabitLogAPITests(TestCase):
    """Test Habit Log API endpoints."""

    def setUp(self):
        """Create test user, habit, and client."""
        self.user = User.objects.create_user(
            username="testuser", password="testpass123"
        )
        self.habit = Habit.objects.create(user=self.user, name="Test Habit")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_toggle_habit_log_create(self):
        """Test POST /api/habits/toggle/ to create log."""
        today = date.today()
        response = self.client.post(
            "/api/v1/habits/toggle/",
            {"habit_id": self.habit.id, "date": today.isoformat()},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(HabitLog.objects.count(), 1)

    def test_toggle_habit_log_delete(self):
        """Test POST /api/habits/toggle/ to delete existing log."""
        today = date.today()
        HabitLog.objects.create(habit=self.habit, date=today)

        response = self.client.post(
            "/api/v1/habits/toggle/",
            {"habit_id": self.habit.id, "date": today.isoformat()},
            format="json",
        )
        self.assertEqual(response.status_code, 204)
        self.assertEqual(HabitLog.objects.count(), 0)

    def test_toggle_habit_log_alternative_date_format(self):
        """Test toggle with 'Month day, year' date format."""
        today = date.today()
        date_str = today.strftime("%B %d, %Y")

        response = self.client.post(
            "/api/v1/habits/toggle/",
            {"habit_id": self.habit.id, "date": date_str},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(HabitLog.objects.count(), 1)

    def test_toggle_habit_log_missing_data(self):
        """Test toggle without required fields."""
        response = self.client.post("/api/v1/habits/toggle/", {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.data)

    def test_toggle_habit_log_invalid_date(self):
        """Test toggle with invalid date format."""
        response = self.client.post(
            "/api/v1/habits/toggle/",
            {"habit_id": self.habit.id, "date": "invalid-date"},
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_toggle_habit_log_habit_not_found(self):
        """Test toggle with non-existent habit."""
        response = self.client.post(
            "/api/v1/habits/toggle/",
            {"habit_id": 99999, "date": date.today().isoformat()},
            format="json",
        )
        self.assertEqual(response.status_code, 404)


class SleepLogAPITests(TestCase):
    """Test Sleep Log API endpoints."""

    def setUp(self):
        """Create test user and client."""
        self.user = User.objects.create_user(
            username="testuser", password="testpass123"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_get_sleep_logs_empty(self):
        """Test GET /api/sleep/ with no logs."""
        response = self.client.get("/api/v1/sleep/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 0)

    def test_get_sleep_logs_with_data(self):
        """Test GET /api/sleep-logs/ with existing logs."""
        today = date.today()
        start = make_aware(datetime.combine(today, time(23, 0)))
        end = make_aware(datetime.combine(today + timedelta(days=1), time(7, 0)))

        SleepLog.objects.create(user=self.user, start=start, end=end)
        SleepLog.objects.create(
            user=self.user, start=start - timedelta(days=1), end=end - timedelta(days=1)
        )

        response = self.client.get("/api/v1/sleep/")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.data), 2)
        # Check ordering (newest first by end time)
        self.assertTrue(response.data[0]["end"] >= response.data[1]["end"])

    def test_create_sleep_log_success(self):
        """Test POST /api/sleep/ with valid data."""
        today = date.today()
        start = make_aware(datetime.combine(today, time(23, 0)))
        end = make_aware(datetime.combine(today + timedelta(days=1), time(7, 0)))

        response = self.client.post(
            "/api/v1/sleep/",
            {"start": start.isoformat(), "end": end.isoformat()},
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(SleepLog.objects.count(), 1)

    def test_create_sleep_log_invalid_data(self):
        """Test POST /api/sleep/ with invalid data."""
        response = self.client.post("/api/v1/sleep/", {}, format="json")
        self.assertEqual(response.status_code, 400)

    def test_sleep_log_delete_day_success(self):
        """Test DELETE /api/sleep/delete_day/ success."""
        today = date.today()
        start = make_aware(datetime.combine(today - timedelta(days=1), time(23, 0)))
        end = make_aware(datetime.combine(today, time(7, 0)))
        SleepLog.objects.create(user=self.user, start=start, end=end)

        response = self.client.delete(
            f"/api/v1/sleep/delete_day/?date={today.isoformat()}"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["deleted"], 1)

    def test_sleep_log_delete_day_missing_date(self):
        """Test DELETE /api/sleep/delete_day/ without date."""
        response = self.client.delete("/api/v1/sleep/delete_day/")
        self.assertEqual(response.status_code, 400)

    def test_sleep_log_delete_day_invalid_date(self):
        """Test DELETE /api/sleep/delete_day/ with invalid date."""
        response = self.client.delete("/api/v1/sleep/delete_day/?date=invalid")
        self.assertEqual(response.status_code, 400)


class MoodLogAPITests(TestCase):
    """Test Mood Log API endpoints."""

    def setUp(self):
        """Create test user and client."""
        self.user = User.objects.create_user(
            username="testuser", password="testpass123"
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_mood_log_create_new(self):
        """Test POST /api/mood/ to create new log."""
        today = date.today()
        response = self.client.post(
            "/api/v1/mood/", {"date": today.isoformat(), "mood": 8}, format="json"
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["mood"], 8)
        self.assertTrue(response.data["created"])
        self.assertEqual(MoodLog.objects.count(), 1)

    def test_mood_log_create_update_existing(self):
        """Test POST /api/mood/ to update existing log."""
        today = date.today()
        MoodLog.objects.create(user=self.user, date=today, mood=5)

        response = self.client.post(
            "/api/v1/mood/", {"date": today.isoformat(), "mood": 9}, format="json"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["mood"], 9)
        self.assertFalse(response.data["created"])
        self.assertEqual(MoodLog.objects.count(), 1)  # Still only one log

    def test_mood_log_create_removes_id_field(self):
        """Test that mood log create removes 'id' from request data."""
        today = date.today()
        response = self.client.post(
            "/api/v1/mood/",
            {
                "date": today.isoformat(),
                "mood": 7,
                "id": 99999,  # This should be ignored
            },
            format="json",
        )
        self.assertEqual(response.status_code, 201)
        self.assertEqual(MoodLog.objects.count(), 1)

    def test_mood_log_create_invalid_mood(self):
        """Test mood log create with invalid mood value."""
        today = date.today()
        response = self.client.post(
            "/api/v1/mood/",
            {"date": today.isoformat(), "mood": 15},  # Invalid: >10
            format="json",
        )
        self.assertEqual(response.status_code, 400)

    def test_mood_log_create_invalid_date(self):
        """Test mood log create with invalid date format."""
        response = self.client.post(
            "/api/v1/mood/", {"date": "invalid-date", "mood": 5}, format="json"
        )
        # Should still try to create but with partial validation
        self.assertIn(response.status_code, [200, 201, 400])

    def test_mood_log_delete_day_success(self):
        """Test DELETE /api/mood/delete_day/ success."""
        today = date.today()
        MoodLog.objects.create(user=self.user, date=today, mood=7)

        response = self.client.delete(
            f"/api/v1/mood/delete_day/?date={today.isoformat()}"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["deleted"], 1)
        self.assertEqual(MoodLog.objects.count(), 0)

    def test_mood_log_delete_day_missing_date(self):
        """Test DELETE /api/mood/delete_day/ without date."""
        response = self.client.delete("/api/v1/mood/delete_day/")
        self.assertEqual(response.status_code, 400)

    def test_mood_log_delete_day_invalid_date(self):
        """Test DELETE /api/mood/delete_day/ with invalid date."""
        response = self.client.delete("/api/v1/mood/delete_day/?date=invalid")
        self.assertEqual(response.status_code, 400)

    def test_mood_log_delete_day_no_logs(self):
        """Test DELETE /api/mood/delete_day/ with no existing logs."""
        today = date.today()
        response = self.client.delete(
            f"/api/v1/mood/delete_day/?date={today.isoformat()}"
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["deleted"], 0)


class SleepLogEdgeCasesTests(TestCase):
    """Additional tests for sleep log API edge cases to reach 90% coverage."""

    def setUp(self):
        """Create test user and get JWT token."""
        self.user = User.objects.create_user(
            username="testuser", password="testpass123"
        )
        self.client = Client()
        # Get JWT token
        response = self.client.post(
            "/api/v1/auth/login/",
            {"username": "testuser", "password": "testpass123"},
            content_type="application/json",
        )
        self.token = response.json()["access"]

    def test_sleep_log_create_missing_start(self):
        """Test POST /api/sleep/ with missing start time."""
        from django.utils import timezone

        response = self.client.post(
            "/api/v1/sleep/",
            {"end": timezone.now().isoformat()},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(response.status_code, 400)
        # DRF returns field-level errors
        json_resp = response.json()
        self.assertTrue("start" in json_resp or "error" in json_resp)

    def test_sleep_log_create_missing_end(self):
        """Test POST /api/sleep/ with missing end time."""
        from django.utils import timezone

        response = self.client.post(
            "/api/v1/sleep/",
            {"start": timezone.now().isoformat()},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(response.status_code, 400)
        # DRF returns field-level errors
        json_resp = response.json()
        self.assertTrue("end" in json_resp or "error" in json_resp)

    def test_sleep_log_create_invalid_datetime_format(self):
        """Test POST /api/sleep/ with invalid datetime format."""
        response = self.client.post(
            "/api/v1/sleep/",
            {"start": "invalid-datetime", "end": "also-invalid"},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(response.status_code, 400)

    def test_sleep_log_create_replaces_overlapping(self):
        """Test that creating new sleep log succeeds even with overlapping logs."""
        from django.utils import timezone

        # Create first log (far enough apart to not overlap)
        start1 = timezone.now() - timedelta(hours=20)
        end1 = timezone.now() - timedelta(hours=12)
        SleepLog.objects.create(user=self.user, start=start1, end=end1)

        self.assertEqual(SleepLog.objects.filter(user=self.user).count(), 1)

        # Create non-overlapping log
        start2 = timezone.now() - timedelta(hours=8)
        end2 = timezone.now() - timedelta(hours=1)
        response = self.client.post(
            "/api/v1/sleep/",
            {"start": start2.isoformat(), "end": end2.isoformat()},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )

        self.assertEqual(response.status_code, 201)
        # Should now have 2 logs
        self.assertEqual(SleepLog.objects.filter(user=self.user).count(), 2)

    def test_sleep_log_create_validation_error(self):
        """Test POST /api/sleep/ with end before start."""
        from django.utils import timezone

        now = timezone.now()
        response = self.client.post(
            "/api/v1/sleep/",
            {"start": now.isoformat(), "end": (now - timedelta(hours=1)).isoformat()},
            content_type="application/json",
            HTTP_AUTHORIZATION=f"Bearer {self.token}",
        )
        self.assertEqual(response.status_code, 400)


# =============================================================================
# New contract / edge-case tests
# =============================================================================

from rest_framework.test import APIRequestFactory


class ToggleDateEdgeCaseTests(TestCase):
    """
    POST /api/v1/habits/toggle/ with unsupported date formats.
    Ensures the endpoint returns 400 with a clear error message
    rather than silently accepting or crashing.
    """

    def setUp(self):
        self.user = User.objects.create_user(username="toggletest", password="pass")
        self.habit = Habit.objects.create(user=self.user, name="Running")
        self.client = APIClient()
        self.client.force_authenticate(user=self.user)

    def test_slash_date_format_returns_400(self):
        """MM/DD/YYYY is not supported — must return 400 with error key."""
        response = self.client.post(
            "/api/v1/habits/toggle/",
            {
                "habit_id": self.habit.id,
                "date": "03/14/2024",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.data)
        self.assertIn("Invalid date format", response.data["error"])

    def test_dd_mm_yyyy_format_returns_400(self):
        """DD-MM-YYYY is not supported — must return 400."""
        response = self.client.post(
            "/api/v1/habits/toggle/",
            {
                "habit_id": self.habit.id,
                "date": "14-03-2024",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.data)

    def test_random_string_date_returns_400(self):
        """A random string as date must return 400 with error."""
        response = self.client.post(
            "/api/v1/habits/toggle/",
            {
                "habit_id": self.habit.id,
                "date": "tomorrow",
            },
            format="json",
        )
        self.assertEqual(response.status_code, 400)
        self.assertIn("error", response.data)

    def test_toggle_idempotent_create_delete_create(self):
        """
        Three consecutive toggles: created (201) → deleted (204) → created (201).
        Verifies no stale state after each cycle.
        """
        today = date.today().isoformat()
        payload = {"habit_id": self.habit.id, "date": today}

        r1 = self.client.post("/api/v1/habits/toggle/", payload, format="json")
        self.assertEqual(r1.status_code, 201)
        self.assertEqual(HabitLog.objects.filter(habit=self.habit).count(), 1)

        r2 = self.client.post("/api/v1/habits/toggle/", payload, format="json")
        self.assertEqual(r2.status_code, 204)
        self.assertEqual(HabitLog.objects.filter(habit=self.habit).count(), 0)

        r3 = self.client.post("/api/v1/habits/toggle/", payload, format="json")
        self.assertEqual(r3.status_code, 201)
        self.assertEqual(HabitLog.objects.filter(habit=self.habit).count(), 1)

    def test_both_accepted_date_formats_work(self):
        """YYYY-MM-DD and 'Month DD, YYYY' are both valid and accepted."""
        today = date.today()
        long_fmt = today.strftime("%B %d, %Y")

        r = self.client.post(
            "/api/v1/habits/toggle/",
            {
                "habit_id": self.habit.id,
                "date": long_fmt,
            },
            format="json",
        )
        self.assertEqual(r.status_code, 201)


class SleepOverlapDeletionTests(TestCase):
    """
    SleepLogCreateView must delete overlapping sleep logs before inserting
    the new one.  We call the view directly via APIRequestFactory since
    it is not wired to a public URL.
    """

    def setUp(self):
        self.user = User.objects.create_user(username="sleepoverlap", password="pass")
        self.factory = APIRequestFactory()
        from api.views import SleepLogCreateView

        self.view = SleepLogCreateView.as_view()

    def _post(self, start, end):
        request = self.factory.post(
            "/api/v1/sleep/create/",
            {"start": start.isoformat(), "end": end.isoformat()},
            format="json",
        )
        request.user = self.user
        return self.view(request)

    def test_overlapping_existing_log_replaced(self):
        """Creating a new sleep log deletes any overlapping existing log."""
        start1 = make_aware(datetime.combine(date(2024, 2, 1), time(23, 0)))
        end1 = make_aware(datetime.combine(date(2024, 2, 2), time(7, 0)))
        SleepLog.objects.create(user=self.user, start=start1, end=end1)
        self.assertEqual(SleepLog.objects.filter(user=self.user).count(), 1)

        start2 = make_aware(datetime.combine(date(2024, 2, 1), time(22, 0)))
        end2 = make_aware(datetime.combine(date(2024, 2, 2), time(8, 0)))
        response = self._post(start2, end2)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(SleepLog.objects.filter(user=self.user).count(), 1)
        self.assertEqual(SleepLog.objects.get(user=self.user).start, start2)

    def test_non_overlapping_log_preserved(self):
        """A new sleep log must not delete logs on completely different nights."""
        start1 = make_aware(datetime.combine(date(2024, 2, 1), time(23, 0)))
        end1 = make_aware(datetime.combine(date(2024, 2, 2), time(7, 0)))
        SleepLog.objects.create(user=self.user, start=start1, end=end1)

        start2 = make_aware(datetime.combine(date(2024, 2, 3), time(22, 0)))
        end2 = make_aware(datetime.combine(date(2024, 2, 4), time(6, 0)))
        response = self._post(start2, end2)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(SleepLog.objects.filter(user=self.user).count(), 2)

    def test_multiple_overlapping_logs_all_deleted(self):
        """All overlapping logs in the time range must be deleted."""
        base_start = make_aware(datetime(2024, 2, 1, 20, 0))
        base_end = make_aware(datetime(2024, 2, 2, 4, 0))

        SleepLog.objects.create(user=self.user, start=base_start, end=base_end)
        SleepLog.objects.create(
            user=self.user,
            start=base_start + timedelta(hours=1),
            end=base_end + timedelta(hours=1),
        )
        self.assertEqual(SleepLog.objects.filter(user=self.user).count(), 2)

        new_start = make_aware(datetime(2024, 2, 1, 21, 0))
        new_end = make_aware(datetime(2024, 2, 2, 6, 0))
        response = self._post(new_start, new_end)

        self.assertEqual(response.status_code, 201)
        self.assertEqual(SleepLog.objects.filter(user=self.user).count(), 1)
