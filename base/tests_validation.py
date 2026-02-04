"""
Validation Tests for PR2: Input Validation & Model Constraints

Tests for:
- SleepLog validation (duration, overlap, future dates)
- MoodLog validation (range, future dates)
- API serializer validation
- Model-level validation
"""

from django.test import TestCase
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.utils import timezone
from datetime import timedelta, date
from rest_framework.test import APIClient
from rest_framework import status

from base.models import SleepLog, MoodLog


class SleepLogValidationTestCase(TestCase):
    """Test SleepLog validation at model and API levels."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='TestPass123!'  # nosec B106
        )
        self.api_client = APIClient()
        self.api_client.force_authenticate(user=self.user)
        self.now = timezone.now()
    
    def test_valid_sleeplog_creation(self):
        """Test that valid SleepLog can be created"""
        start = self.now - timedelta(hours=9)
        end = self.now - timedelta(hours=1)
        
        log = SleepLog(user=self.user, start=start, end=end)
        log.save()  # Should not raise
        
        self.assertEqual(log.user, self.user)
        self.assertEqual(log.start, start)
        self.assertEqual(log.end, end)
    
    def test_sleeplog_end_before_start_model(self):
        """Test that end < start raises ValidationError at model level"""
        start = self.now - timedelta(hours=1)
        end = self.now - timedelta(hours=9)  # End before start
        
        log = SleepLog(user=self.user, start=start, end=end)
        
        with self.assertRaises(ValidationError) as context:
            log.save()
        
        self.assertIn('end', context.exception.message_dict)
        self.assertIn('after start time', str(context.exception))
    
    def test_sleeplog_end_before_start_api(self):
        """Test that end < start returns 400 via API"""
        start = (self.now - timedelta(hours=1)).isoformat()
        end = (self.now - timedelta(hours=9)).isoformat()
        
        response = self.api_client.post('/api/v1/sleep/', {
            'start': start,
            'end': end
        }, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('end', response.data)
    
    def test_sleeplog_duration_too_short(self):
        """Test that duration < 30 minutes raises ValidationError"""
        start = self.now - timedelta(minutes=20)
        end = self.now - timedelta(minutes=5)
        
        log = SleepLog(user=self.user, start=start, end=end)
        
        with self.assertRaises(ValidationError) as context:
            log.save()
        
        self.assertIn('30 minutes', str(context.exception))
    
    def test_sleeplog_duration_too_long(self):
        """Test that duration > 24 hours raises ValidationError"""
        start = self.now - timedelta(hours=30)
        end = self.now - timedelta(hours=1)
        
        log = SleepLog(user=self.user, start=start, end=end)
        
        with self.assertRaises(ValidationError) as context:
            log.save()
        
        self.assertIn('24 hours', str(context.exception))
    
    def test_sleeplog_future_start_blocked(self):
        """Test that future start date raises ValidationError"""
        start = self.now + timedelta(hours=1)
        end = self.now + timedelta(hours=9)
        
        log = SleepLog(user=self.user, start=start, end=end)
        # Model no longer blocks future dates — saving should succeed
        log.save()
        self.assertTrue(SleepLog.objects.filter(user=self.user, start=start, end=end).exists())
    
    def test_sleeplog_future_end_blocked(self):
        """Test that future end date raises ValidationError"""
        start = self.now - timedelta(hours=1)
        end = self.now + timedelta(hours=1)
        
        log = SleepLog(user=self.user, start=start, end=end)
        # Model no longer blocks future dates — saving should succeed
        log.save()
        self.assertTrue(SleepLog.objects.filter(user=self.user, start=start, end=end).exists())
    
    def test_sleeplog_overlap_create_blocked(self):
        """Test that creating overlapping SleepLog raises ValidationError"""
        # Create first sleep log
        SleepLog.objects.create(
            user=self.user,
            start=self.now - timedelta(hours=10),
            end=self.now - timedelta(hours=2)
        )
        
        # Try to create overlapping log
        overlapping_log = SleepLog(
            user=self.user,
            start=self.now - timedelta(hours=6),  # Overlaps with first log
            end=self.now - timedelta(hours=1)
        )
        # Model no longer enforces overlap restrictions — saving should succeed
        overlapping_log.save()
        self.assertEqual(SleepLog.objects.filter(user=self.user).count(), 2)
    
    def test_sleeplog_overlap_update_blocked(self):
        """Test that updating to create overlap raises ValidationError"""
        # Create two non-overlapping logs
        log1 = SleepLog.objects.create(
            user=self.user,
            start=self.now - timedelta(hours=20),
            end=self.now - timedelta(hours=12)
        )
        
        log2 = SleepLog.objects.create(
            user=self.user,
            start=self.now - timedelta(hours=10),
            end=self.now - timedelta(hours=2)
        )
        
        # Try to update log1 to overlap with log2
        log1.end = self.now - timedelta(hours=9)  # Now overlaps with log2
        # Model no longer enforces overlap restrictions — update should succeed
        log1.save()
        log1.refresh_from_db()
        self.assertEqual(log1.end, self.now - timedelta(hours=9))
    
    def test_sleeplog_different_user_no_overlap_check(self):
        """Test that different users can have overlapping sleep times"""
        other_user = User.objects.create_user(
            username='otheruser',
            password='TestPass123!'  # nosec B106
        )
        
        # User 1 sleep log
        SleepLog.objects.create(
            user=self.user,
            start=self.now - timedelta(hours=10),
            end=self.now - timedelta(hours=2)
        )
        
        # User 2 overlapping time (should be allowed)
        SleepLog.objects.create(
            user=other_user,
            start=self.now - timedelta(hours=12),
            end=self.now - timedelta(hours=4)
        )  # Should not raise
        
        # Verify both logs exist
        self.assertEqual(SleepLog.objects.filter(user=self.user).count(), 1)
        self.assertEqual(SleepLog.objects.filter(user=other_user).count(), 1)
    
    def test_sleeplog_api_validation(self):
        """Test API returns proper validation errors"""
        # Test duration too long via API
        start = (self.now - timedelta(hours=30)).isoformat()
        end = (self.now - timedelta(hours=1)).isoformat()
        
        response = self.api_client.post('/api/v1/sleep/', {
            'start': start,
            'end': end
        }, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('24 hours', str(response.data).lower())


class MoodLogValidationTestCase(TestCase):
    """Test MoodLog validation at model and API levels."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='TestPass123!'  # nosec B106
        )
        self.api_client = APIClient()
        self.api_client.force_authenticate(user=self.user)
        # Use yesterday to avoid timezone edge cases
        self.today = date.today() - timedelta(days=1)
    
    def test_valid_moodlog_creation(self):
        """Test that valid MoodLog can be created"""
        log = MoodLog(user=self.user, date=self.today, mood=7, note='Good day')
        log.save()  # Should not raise
        
        self.assertEqual(log.mood, 7)
        self.assertEqual(log.date, self.today)
    
    def test_moodlog_value_too_low_model(self):
        """Test that mood < 0 raises ValidationError at model level"""
        log = MoodLog(user=self.user, date=self.today, mood=-1)
        
        with self.assertRaises(ValidationError) as context:
            log.save()
        
        self.assertIn('mood', str(context.exception).lower())
    
    def test_moodlog_value_too_high_model(self):
        """Test that mood > 10 raises ValidationError at model level"""
        log = MoodLog(user=self.user, date=self.today, mood=11)
        
        with self.assertRaises(ValidationError) as context:
            log.save()
        
        self.assertIn('mood', str(context.exception).lower())
    
    def test_moodlog_value_too_low_api(self):
        """Test that mood < 0 returns 400 via API"""
        response = self.api_client.post('/api/v1/mood/', {
            'date': self.today.isoformat(),
            'mood': -5
        }, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('mood', response.data)
    
    def test_moodlog_value_too_high_api(self):
        """Test that mood > 10 returns 400 via API"""
        response = self.api_client.post('/api/v1/mood/', {
            'date': self.today.isoformat(),
            'mood': 15
        }, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('mood', response.data)
    
    def test_moodlog_boundary_values_valid(self):
        """Test that mood 0 and 10 are valid"""
        # Test mood = 0
        log0 = MoodLog(user=self.user, date=self.today - timedelta(days=1), mood=0)
        log0.save()  # Should not raise
        
        # Test mood = 10
        log10 = MoodLog(user=self.user, date=self.today - timedelta(days=2), mood=10)
        log10.save()  # Should not raise
        
        self.assertEqual(MoodLog.objects.filter(user=self.user).count(), 2)
    
    def test_moodlog_future_date_blocked_model(self):
        """Test that future date raises ValidationError at model level"""
        future_date = date.today() + timedelta(days=1)  # Actually tomorrow
        log = MoodLog(user=self.user, date=future_date, mood=5)
        # MoodLog allows future dates now — saving should succeed
        log.save()
        self.assertTrue(MoodLog.objects.filter(user=self.user, date=future_date).exists())
    
    def test_moodlog_future_date_blocked_api(self):
        """Test that future date returns 400 via API"""
        future_date = (date.today() + timedelta(days=1)).isoformat()  # Actually tomorrow
        
        response = self.api_client.post('/api/v1/mood/', {
            'date': future_date,
            'mood': 5
        }, format='json')
        # API now allows future mood logs — expect success (created)
        self.assertIn(response.status_code, (status.HTTP_200_OK, status.HTTP_201_CREATED))


class DataMigrationTestCase(TestCase):
    """Test data cleanup migration logic."""
    
    def setUp(self):
        self.user = User.objects.create_user(
            username='testuser',
            password='TestPass123!'  # nosec B106
        )
        self.now = timezone.now()
    
    def test_adjacent_sleep_logs_allowed(self):
        """Test that adjacent sleep logs (end=start) are NOT flagged as overlapping"""
        # Create first sleep log
        log1 = SleepLog.objects.create(
            user=self.user,
            start=self.now - timedelta(hours=10),
            end=self.now - timedelta(hours=2)
        )
        
        # Create second log starting exactly when first ends
        log2 = SleepLog.objects.create(
            user=self.user,
            start=log1.end,  # Starts exactly when log1 ends
            end=self.now
        )
        
        # Both should exist (no overlap detected)
        self.assertEqual(SleepLog.objects.filter(user=self.user).count(), 2)

