"""
Tests for SleepService - sleep tracking service layer.

Tests cover:
- Day sleep summary calculation
- Week/month range summaries
- Edge cases (no sleep logs, multiple overlapping logs)
- Night period calculation (18:00 to 18:00)
"""

from datetime import date, datetime, time, timedelta

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils.timezone import make_aware

from base.models import SleepLog
from base.services import SleepService


class SleepServiceTestCase(TestCase):
    """Test SleepService calculations."""

    def setUp(self):
        """Create test user and initialize service."""
        self.user = User.objects.create_user(
            username="testuser", password="testpass123"
        )
        self.service = SleepService()
        # Use a date in the past to avoid future date validation errors
        self.test_date = date(2024, 2, 2)  # Friday, Feb 2, 2024 (past date)

    def test_day_summary_no_sleep(self):
        """Test day summary when user has no sleep logs."""
        summary = self.service.get_day_summary(self.user, self.test_date)

        self.assertEqual(summary.sleep_time_str, "–")
        self.assertEqual(summary.total_sleep, timedelta(0))

    def test_day_summary_with_sleep_log(self):
        """Test day summary with a single sleep log."""
        # Night Feb 1 18:00 to Feb 2 02:00 (8 hours)
        night_start = make_aware(
            datetime.combine(self.test_date - timedelta(days=1), time(18, 0))
        )
        night_end = make_aware(datetime.combine(self.test_date, time(2, 0)))

        SleepLog.objects.create(user=self.user, start=night_start, end=night_end)

        summary = self.service.get_day_summary(self.user, self.test_date)

        self.assertEqual(summary.sleep_time_str, "8h 0min")
        self.assertEqual(summary.total_sleep, timedelta(hours=8))

    def test_day_summary_partial_overlap(self):
        """Test day summary when sleep log partially overlaps night period."""
        # Sleep from 16:00 to 20:00 (4 hours total, 2 hours in night period)
        start = make_aware(
            datetime.combine(self.test_date - timedelta(days=1), time(16, 0))
        )
        end = make_aware(
            datetime.combine(self.test_date - timedelta(days=1), time(20, 0))
        )

        SleepLog.objects.create(user=self.user, start=start, end=end)

        summary = self.service.get_day_summary(self.user, self.test_date)

        # Only 2 hours overlap with night period (18:00-20:00)
        self.assertEqual(summary.total_sleep, timedelta(hours=2))
        self.assertEqual(summary.sleep_time_str, "2h 0min")

    def test_day_summary_multiple_logs_uses_newest(self):
        """Test that only the newest sleep log is used."""
        # Old log
        old_start = make_aware(
            datetime.combine(self.test_date - timedelta(days=2), time(18, 0))
        )
        old_end = make_aware(
            datetime.combine(self.test_date - timedelta(days=1), time(2, 0))
        )
        SleepLog.objects.create(user=self.user, start=old_start, end=old_end)

        # New log (different day, no overlap)
        new_start = make_aware(
            datetime.combine(self.test_date - timedelta(days=1), time(22, 0))
        )
        new_end = make_aware(datetime.combine(self.test_date, time(6, 0)))
        SleepLog.objects.create(user=self.user, start=new_start, end=new_end)

        summary = self.service.get_day_summary(self.user, self.test_date)

        # Should use new log: 22:00 to 06:00 = 8 hours
        self.assertEqual(summary.total_sleep, timedelta(hours=8))

    def test_week_summary(self):
        """Test week summary calculation."""
        # Create sleep logs for 3 consecutive days
        week_start = self.test_date - timedelta(days=self.test_date.weekday())  # Monday
        for i in range(3):
            day = week_start + timedelta(days=i)
            start = make_aware(datetime.combine(day - timedelta(days=1), time(22, 0)))
            end = make_aware(datetime.combine(day, time(6, 0)))
            SleepLog.objects.create(user=self.user, start=start, end=end)

        summary = self.service.get_week_summary(self.user, week_start)

        self.assertEqual(len(summary.days), 7)
        self.assertEqual(len(summary.daily_summaries), 7)

        # First 3 days should have sleep data
        days_with_sleep = sum(
            1 for s in summary.daily_summaries if s.total_sleep > timedelta(0)
        )
        self.assertEqual(days_with_sleep, 3)

        # Average: (8+8+8) / 3 = 8 hours
        self.assertEqual(summary.average_sleep, timedelta(hours=8))

    def test_month_summary(self):
        """Test month summary calculation."""
        # Create sleep logs for Feb 1-5 (2024 - past date)
        for day_num in range(1, 6):
            day = date(2024, 2, day_num)
            start = make_aware(datetime.combine(day - timedelta(days=1), time(22, 0)))
            end = make_aware(datetime.combine(day, time(6, 0)))
            SleepLog.objects.create(user=self.user, start=start, end=end)

        summary = self.service.get_month_summary(self.user, 2024, 2)

        # February 2024 has 29 days (leap year)
        self.assertEqual(len(summary.days), 29)
        self.assertEqual(len(summary.daily_summaries), 29)

        # First 5 days have sleep data
        for i in range(5):
            self.assertEqual(summary.daily_summaries[i].total_sleep, timedelta(hours=8))

        # Average: (8*5) / 5 = 8 hours
        self.assertEqual(summary.average_sleep, timedelta(hours=8))

    def test_night_period_boundaries(self):
        """Test that night period is correctly calculated (18:00 to 18:00)."""
        # Sleep exactly within night period
        start = make_aware(
            datetime.combine(self.test_date - timedelta(days=1), time(18, 0))
        )
        end = make_aware(datetime.combine(self.test_date, time(18, 0)))
        SleepLog.objects.create(user=self.user, start=start, end=end)

        summary = self.service.get_day_summary(self.user, self.test_date)

        # Full 24 hours of sleep
        self.assertEqual(summary.total_sleep, timedelta(hours=24))

    def test_average_sleep_excludes_zero_days(self):
        """Test that average sleep calculation excludes days with no sleep."""
        # Create sleep logs for only 2 days
        for i in range(2):
            day = self.test_date + timedelta(days=i)
            start = make_aware(datetime.combine(day - timedelta(days=1), time(22, 0)))
            end = make_aware(datetime.combine(day, time(6, 0)))
            SleepLog.objects.create(user=self.user, start=start, end=end)

        summary = self.service.get_week_summary(self.user, self.test_date)

        # Average should be 8 hours (only counting 2 days with sleep, not 7)
        self.assertEqual(summary.average_sleep, timedelta(hours=8))

    def test_different_users_isolated(self):
        """Test that sleep data is properly isolated between users."""
        other_user = User.objects.create_user(
            username="otheruser", password="testpass123"
        )

        # Create sleep log for other user
        start = make_aware(
            datetime.combine(self.test_date - timedelta(days=1), time(22, 0))
        )
        end = make_aware(datetime.combine(self.test_date, time(6, 0)))
        SleepLog.objects.create(user=other_user, start=start, end=end)

        # Test user should see no sleep
        summary = self.service.get_day_summary(self.user, self.test_date)
        self.assertEqual(summary.total_sleep, timedelta(0))

        # Other user should see their sleep
        summary_other = self.service.get_day_summary(other_user, self.test_date)
        self.assertEqual(summary_other.total_sleep, timedelta(hours=8))


class SleepServiceBoundaryTests(TestCase):
    """
    Boundary tests for the night-period calculation in SleepService.

    Night period for wake-up date D:
        start  = 18:00 on (D - 1)
        end    = 18:00 on D

    A sleep log overlaps the period if:
        log.start < night_end  AND  log.end > night_start
    """

    def setUp(self):
        self.user = User.objects.create_user(username="boundtest", password="pass")
        self.service = SleepService()
        self.test_date = date(2024, 3, 1)  # past date

    # -- helpers ----------------------------------------------------------

    def _night_start(self):
        return make_aware(
            datetime.combine(self.test_date - timedelta(days=1), time(18, 0))
        )

    def _night_end(self):
        return make_aware(datetime.combine(self.test_date, time(18, 0)))

    def _summary(self):
        return self.service.get_day_summary(self.user, self.test_date)

    # -- boundary cases ---------------------------------------------------

    def test_log_starting_exactly_at_night_start_is_counted(self):
        """Log starting at 18:00 D-1 (= night_start) must be counted."""
        SleepLog.objects.create(
            user=self.user,
            start=self._night_start(),
            end=self._night_start() + timedelta(hours=8),
        )
        summary = self._summary()
        self.assertEqual(summary.total_sleep, timedelta(hours=8))

    def test_log_ending_exactly_at_night_end_is_counted(self):
        """Log ending at 18:00 D (= night_end) must be counted in full."""
        SleepLog.objects.create(
            user=self.user,
            start=self._night_end() - timedelta(hours=8),
            end=self._night_end(),
        )
        summary = self._summary()
        self.assertEqual(summary.total_sleep, timedelta(hours=8))

    def test_log_ending_exactly_at_night_start_is_excluded(self):
        """Log ending exactly at night_start (18:00 D-1) must NOT be counted.

        Overlap condition: log.end > night_start — equality means no overlap.
        """
        SleepLog.objects.create(
            user=self.user,
            start=self._night_start() - timedelta(hours=8),
            end=self._night_start(),  # ends exactly when night starts — not >
        )
        summary = self._summary()
        self.assertEqual(summary.total_sleep, timedelta(0))

    def test_log_starting_exactly_at_night_end_is_excluded(self):
        """Log starting at night_end (18:00 D) must NOT be counted.

        Overlap condition: log.start < night_end — equality means no overlap.
        """
        SleepLog.objects.create(
            user=self.user,
            start=self._night_end(),
            end=self._night_end() + timedelta(hours=8),
        )
        summary = self._summary()
        self.assertEqual(summary.total_sleep, timedelta(0))

    def test_partial_overlap_at_start_boundary(self):
        """Log that starts before night_start and ends inside the period
        should only count the overlapping portion."""
        # Starts 2h before night window, ends 4h inside it
        SleepLog.objects.create(
            user=self.user,
            start=self._night_start() - timedelta(hours=2),
            end=self._night_start() + timedelta(hours=4),
        )
        summary = self._summary()
        self.assertEqual(summary.total_sleep, timedelta(hours=4))

    def test_partial_overlap_at_end_boundary(self):
        """Log spanning past night_end should only count up to night_end."""
        # Starts 4h before night_end, extends 2h past it
        SleepLog.objects.create(
            user=self.user,
            start=self._night_end() - timedelta(hours=4),
            end=self._night_end() + timedelta(hours=2),
        )
        summary = self._summary()
        self.assertEqual(summary.total_sleep, timedelta(hours=4))

    def test_full_24h_period_sleep(self):
        """Log covering the exact night window returns 24 hours of sleep."""
        SleepLog.objects.create(
            user=self.user,
            start=self._night_start(),
            end=self._night_end(),
        )
        summary = self._summary()
        self.assertEqual(summary.total_sleep, timedelta(hours=24))

    def test_sleep_entirely_before_night_start_excluded(self):
        """Log ending before night_start is entirely outside the period."""
        SleepLog.objects.create(
            user=self.user,
            start=self._night_start() - timedelta(hours=6),
            end=self._night_start() - timedelta(hours=1),
        )
        summary = self._summary()
        self.assertEqual(summary.total_sleep, timedelta(0))

    def test_sleep_entirely_after_night_end_excluded(self):
        """Log starting after night_end is entirely outside the period."""
        SleepLog.objects.create(
            user=self.user,
            start=self._night_end() + timedelta(hours=1),
            end=self._night_end() + timedelta(hours=9),
        )
        summary = self._summary()
        self.assertEqual(summary.total_sleep, timedelta(0))
