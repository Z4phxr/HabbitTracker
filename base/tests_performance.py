"""
Performance tests for N+1 query detection.

These tests ensure that views and API endpoints use optimized querysets
with select_related/prefetch_related to avoid N+1 queries.
"""

from django.test import TestCase, Client
from django.contrib.auth.models import User
from django.test.utils import override_settings
from django.db import connection
from django.test.utils import CaptureQueriesContext
from datetime import date, datetime, timedelta, time
from base.models import Habit, HabitLog, MoodLog, SleepLog
from django.utils.timezone import make_aware


class RivioPerformanceTests(TestCase):
    """Performance tests for habit tracking views."""
    
    def setUp(self):
        """Create test user and habits."""
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.client = Client()
        self.client.login(username='testuser', password='testpass123')
        
        # Create 5 habits
        self.habits = []
        for i in range(5):
            habit = Habit.objects.create(
                user=self.user,
                name=f'Habit {i+1}',
                archived=False
            )
            self.habits.append(habit)
        
        # Create logs for a week (7 days * 5 habits = 35 logs)
        today = date.today()
        week_start = today - timedelta(days=today.weekday())
        for i in range(7):
            day = week_start + timedelta(days=i)
            for habit in self.habits:
                HabitLog.objects.create(
                    habit=habit,
                    date=day,
                    completed=True
                )
    
    def test_habit_week_view_query_count(self):
        """
        Test that habit week view doesn't have N+1 queries.
        
        Expected queries:
        1. Session query (user authentication)
        2. User query
        3. Habits query (filter by user)
        4. HabitLog query with select_related (all logs for week)
        
        Total: ~4-6 queries (regardless of number of habits/logs)
        
        REGRESSION TEST: assertNumQueries ensures optimization stays in place.
        """
        with CaptureQueriesContext(connection) as context:
            response = self.client.get('/track/habits/week/')
            self.assertEqual(response.status_code, 200)
        
        # Should be around 4-6 queries, NOT 4 + 35 (N+1)
        query_count = len(context.captured_queries)
        self.assertLessEqual(
            query_count, 
            9,
            f"Too many queries ({query_count}). Expected ≤9 but got {query_count}. "
            f"This might indicate N+1 query problem.\n"
            f"Queries: {[q['sql'] for q in context.captured_queries]}"
        )
        
        # REGRESSION TEST: Strict query count (should be 5 with appearance)
        with self.assertNumQueries(5):
            response = self.client.get('/track/habits/week/')
            self.assertEqual(response.status_code, 200)
    
    def test_habit_month_view_query_count(self):
        """
        Test that habit month view doesn't have N+1 queries.
        
        Similar to week view, should have constant number of queries
        regardless of the number of logs.
        """
        # Create more logs for the month
        today = date.today()
        month_start = today.replace(day=1)
        
        # Add logs for 10 more days
        for i in range(10, 20):
            try:
                day = month_start.replace(day=i)
                for habit in self.habits:
                    HabitLog.objects.get_or_create(
                        habit=habit,
                        date=day,
                        defaults={'completed': True}
                    )
            except ValueError:
                # Skip if day doesn't exist in month
                pass
        
        with CaptureQueriesContext(connection) as context:
            response = self.client.get('/track/habits/month/')
            self.assertEqual(response.status_code, 200)
        
        query_count = len(context.captured_queries)
        self.assertLessEqual(
            query_count,
            9,
            f"Too many queries ({query_count}) for month view. Expected ≤9."
        )


class MoodTrackerPerformanceTests(TestCase):
    """Performance tests for mood tracking views."""
    
    def setUp(self):
        """Create test user and mood logs."""
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.client = Client()
        self.client.login(username='testuser', password='testpass123')
        
        # Create mood logs for a week
        today = date.today()
        week_start = today - timedelta(days=today.weekday())
        for i in range(7):
            day = week_start + timedelta(days=i)
            MoodLog.objects.create(
                user=self.user,
                date=day,
                mood=5 + (i % 6)  # Mood 5-10
            )
    
    def test_mood_week_view_query_count(self):
        """
        Test that mood week view doesn't have N+1 queries.
        
        Expected queries:
        1. Session query
        2. User query
        3. MoodLog query with select_related
        
        Total: ~3-5 queries
        
        REGRESSION TEST: assertNumQueries for strict query control.
        """
        with CaptureQueriesContext(connection) as context:
            response = self.client.get('/track/mood/week/')
            self.assertEqual(response.status_code, 200)
        
        query_count = len(context.captured_queries)
        self.assertLessEqual(
            query_count,
            8,
            f"Too many queries ({query_count}) for mood week view. Expected ≤8."
        )
        
        # REGRESSION TEST: Ensure query count stays low
        with self.assertNumQueries(4):
            response = self.client.get('/track/mood/week/')
            self.assertEqual(response.status_code, 200)
    
    def test_mood_month_view_query_count(self):
        """Test mood month view query count."""
        # Add more mood logs for the month
        today = date.today()
        month_start = today.replace(day=1)
        
        for i in range(10, 25):
            try:
                day = month_start.replace(day=i)
                MoodLog.objects.get_or_create(
                    user=self.user,
                    date=day,
                    defaults={'mood': 5}
                )
            except ValueError:
                pass
        
        with CaptureQueriesContext(connection) as context:
            response = self.client.get(f'/track/mood/month/?month={month_start.strftime("%Y-%m")}')
            self.assertEqual(response.status_code, 200)
        
        query_count = len(context.captured_queries)
        self.assertLessEqual(
            query_count,
            9,
            f"Too many queries ({query_count}) for mood month view. Expected ≤9."
        )


class SleepTrackerPerformanceTests(TestCase):
    """Performance tests for sleep tracking views."""
    
    def setUp(self):
        """Create test user and sleep logs."""
        self.user = User.objects.create_user(
            username='testuser',
            password='testpass123'
        )
        self.client = Client()
        self.client.login(username='testuser', password='testpass123')
        
        # Create sleep logs for a week
        today = date.today()
        week_start = today - timedelta(days=today.weekday())
        
        for i in range(7):
            day = week_start + timedelta(days=i)
            # Sleep from 11pm to 7am
            start = make_aware(datetime.combine(day - timedelta(days=1), time(23, 0)))
            end = make_aware(datetime.combine(day, time(7, 0)))
            SleepLog.objects.create(
                user=self.user,
                start=start,
                end=end
            )
    
    def test_sleep_week_view_query_count(self):
        """
        Test that sleep week view uses optimized queries.
        
        SleepService now uses batch fetching to get all logs in a single query
        instead of one query per day.
        
        Expected: ~4-8 queries for week view (down from ~15)
        - Session/auth queries
        - Single batch fetch for all 7 days
        
        REGRESSION TEST: assertNumQueries ensures batch optimization stays.
        """
        with CaptureQueriesContext(connection) as context:
            response = self.client.get('/track/sleep/week/')
            self.assertEqual(response.status_code, 200)
        
        query_count = len(context.captured_queries)
        # With batch fetching: should be ~4-8 queries (not 7-15)
        self.assertLessEqual(
            query_count,
            8,
            f"Too many queries ({query_count}) for sleep week view. Expected ≤8 with batch fetching."
        )
        
        # REGRESSION TEST: Strict query count check (batch optimization)
        with self.assertNumQueries(4):
            # 1: session, 2: user, 3: batch sleep logs fetch, 4: appearance
            response = self.client.get('/track/sleep/week/')
            self.assertEqual(response.status_code, 200)
    
    def test_sleep_month_view_query_count(self):
        """Test sleep month view query count with batch fetching."""
        # Add more sleep logs
        today = date.today()
        month_start = today.replace(day=1)
        
        for i in range(10, 20):
            try:
                day = month_start.replace(day=i)
                start = make_aware(datetime.combine(day - timedelta(days=1), time(23, 0)))
                end = make_aware(datetime.combine(day, time(7, 0)))
                SleepLog.objects.get_or_create(
                    user=self.user,
                    start=start,
                    end=end
                )
            except ValueError:
                pass
        
        with CaptureQueriesContext(connection) as context:
            response = self.client.get(f'/track/sleep/month/?month={month_start.strftime("%Y-%m")}')
            self.assertEqual(response.status_code, 200)
        
        query_count = len(context.captured_queries)
        # With batch fetching: ~4-10 queries (down from ~40)
        # Single query fetches all logs for entire month
        self.assertLessEqual(
            query_count,
            10,
            f"Too many queries ({query_count}) for sleep month view. Expected ≤10 with batch fetching."
        )


class APIPerformanceTests(TestCase):
    """Performance tests for API endpoints."""
    
    def setUp(self):
        """Create test user and data."""
        self.user = User.objects.create_user(
            username='apiuser',
            password='testpass123'
        )
        self.client = Client()
        self.client.login(username='apiuser', password='testpass123')
        
        # Create habits
        for i in range(10):
            Habit.objects.create(
                user=self.user,
                name=f'API Habit {i+1}'
            )
    
    def test_api_get_habits_query_count(self):
        """
        Test that API habits endpoint doesn't have N+1 queries.
        
        Expected:
        1. Session query
        2. User query
        3. Habits query with select_related
        
        Total: ~3-5 queries
        """
        with CaptureQueriesContext(connection) as context:
            response = self.client.get('/api/v1/habits/')
            self.assertEqual(response.status_code, 200)
        
        query_count = len(context.captured_queries)
        self.assertLessEqual(
            query_count,
            6,
            f"Too many queries ({query_count}) for API habits. Expected ≤6."
        )

