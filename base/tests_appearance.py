from django.test import TestCase, RequestFactory, override_settings
from django.contrib.auth.models import User
from django.utils import timezone
import datetime
from unittest.mock import patch

from base.context_processors import appearance_context
from base.models import UserAppearance
from base.utils import THEME_CONFIG


class DailyRotationTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user = User.objects.create_user(username='tester', password='pass')
        # ensure appearance exists
        self.appearance = UserAppearance.get_or_create_for_user(self.user)
        self.appearance.background_mode = 'daily'
        self.appearance.save()

    def _get_background_for_date(self, mocked_datetime):
        req = self.factory.get('/')
        req.user = self.user
        with patch('django.utils.timezone.now', return_value=mocked_datetime):
            ctx = appearance_context(req)
        return ctx.get('background_image'), ctx.get('theme_key')

    @override_settings(TIME_ZONE='UTC')
    def test_daily_rotation_changes_across_dates(self):
        # pick two dates
        dt1 = datetime.datetime(2026, 3, 1, 12, 0, tzinfo=datetime.timezone.utc)
        dt2 = datetime.datetime(2026, 3, 2, 12, 0, tzinfo=datetime.timezone.utc)

        img1, key1 = self._get_background_for_date(dt1)
        img2, key2 = self._get_background_for_date(dt2)

        self.assertIn(key1, THEME_CONFIG)
        self.assertIn(key2, THEME_CONFIG)

        # And the background image should differ for these two dates
        self.assertNotEqual(img1, img2, "Daily rotation should pick different backgrounds on different dates")

    @override_settings(TIME_ZONE='UTC')
    def test_respects_timezone(self):
        dt_local = datetime.datetime(2026, 3, 1, 23, 0, tzinfo=datetime.timezone.utc)
        dt_next = datetime.datetime(2026, 3, 2, 2, 0, tzinfo=datetime.timezone.utc)

        img1, key1 = self._get_background_for_date(dt_local)
        img2, key2 = self._get_background_for_date(dt_next)

        self.assertIn(key1, THEME_CONFIG)
        self.assertIn(key2, THEME_CONFIG)
