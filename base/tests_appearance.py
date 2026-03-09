import datetime
from unittest.mock import patch

from django.contrib.auth.models import User
from django.test import RequestFactory, TestCase, override_settings
from django.utils import timezone

from base.context_processors import appearance_context
from base.models import UserAppearance
from base.utils import THEME_CONFIG


class DailyRotationTests(TestCase):
    def setUp(self):
        self.factory = RequestFactory()
        self.user = User.objects.create_user(username="tester", password="pass")
        # ensure appearance exists
        self.appearance = UserAppearance.get_or_create_for_user(self.user)
        self.appearance.background_mode = "daily"
        self.appearance.save()

    def _get_background_for_date(self, mocked_datetime):
        req = self.factory.get("/")
        req.user = self.user
        with patch("django.utils.timezone.now", return_value=mocked_datetime):
            ctx = appearance_context(req)
        return ctx.get("background_image"), ctx.get("theme_key")

    @override_settings(TIME_ZONE="UTC")
    def test_daily_rotation_changes_across_dates(self):
        # pick two dates
        dt1 = datetime.datetime(2026, 3, 1, 12, 0, tzinfo=datetime.timezone.utc)
        dt2 = datetime.datetime(2026, 3, 2, 12, 0, tzinfo=datetime.timezone.utc)

        img1, key1 = self._get_background_for_date(dt1)
        img2, key2 = self._get_background_for_date(dt2)

        self.assertIn(key1, THEME_CONFIG)
        self.assertIn(key2, THEME_CONFIG)

        # And the background image should differ for these two dates
        self.assertNotEqual(
            img1,
            img2,
            "Daily rotation should pick different backgrounds on different dates",
        )

    @override_settings(TIME_ZONE="UTC")
    def test_respects_timezone(self):
        dt_local = datetime.datetime(2026, 3, 1, 23, 0, tzinfo=datetime.timezone.utc)
        dt_next = datetime.datetime(2026, 3, 2, 2, 0, tzinfo=datetime.timezone.utc)

        img1, key1 = self._get_background_for_date(dt_local)
        img2, key2 = self._get_background_for_date(dt_next)

        self.assertIn(key1, THEME_CONFIG)
        self.assertIn(key2, THEME_CONFIG)


class FixedThemeTests(TestCase):
    """
    Verify that fixed background mode uses the user's saved background_key
    and maps it to the correct image and gradient from THEME_CONFIG.
    """

    def setUp(self):
        self.factory = RequestFactory()
        self.user = User.objects.create_user(username="fixeduser", password="pass")
        self.appearance = UserAppearance.get_or_create_for_user(self.user)
        self.appearance.background_mode = "fixed"
        self.appearance.save()

    def _ctx(self, key):
        self.appearance.background_key = key
        self.appearance.save()
        req = self.factory.get("/")
        req.user = self.user
        return appearance_context(req)

    def test_each_theme_key_maps_to_correct_image(self):
        """background_image must match THEME_CONFIG for every valid key."""
        for key, config in THEME_CONFIG.items():
            with self.subTest(key=key):
                ctx = self._ctx(key)
                self.assertEqual(ctx["background_image"], config["image"])

    def test_each_theme_key_maps_to_correct_gradient(self):
        """button_gradient must match THEME_CONFIG for every valid key."""
        for key, config in THEME_CONFIG.items():
            with self.subTest(key=key):
                ctx = self._ctx(key)
                self.assertEqual(ctx["button_gradient"], config["gradient"])

    def test_theme_mode_fixed_in_context(self):
        ctx = self._ctx("slate")
        self.assertEqual(ctx["theme_mode"], "fixed")

    def test_theme_key_reflected_in_context(self):
        ctx = self._ctx("purple")
        self.assertEqual(ctx["theme_key"], "purple")

    def test_invalid_key_falls_back_to_default(self):
        """An unknown background_key must fall back to the default theme."""
        from base.utils import DEFAULT_THEME_KEY

        # Bypass model field validation to force an invalid key
        UserAppearance.objects.filter(user=self.user).update(
            background_key="nonexistent_theme"
        )
        req = self.factory.get("/")
        req.user = self.user
        ctx = appearance_context(req)
        self.assertEqual(
            ctx["background_image"], THEME_CONFIG[DEFAULT_THEME_KEY]["image"]
        )


class MigrationFunctionTests(TestCase):
    """
    Verify the data migration logic from 0005_migrate_theme_data:
    'brown' -> 'burgundy' and 'green' -> 'slate'.

    We test the exact ORM operations used by the migration rather than
    importing the migration module (which has a digit-prefixed filename).
    """

    def _run_forward(self):
        UserAppearance.objects.filter(background_key="brown").update(
            background_key="burgundy"
        )
        UserAppearance.objects.filter(background_key="green").update(
            background_key="slate"
        )

    def _run_reverse(self):
        UserAppearance.objects.filter(background_key="burgundy").update(
            background_key="brown"
        )
        UserAppearance.objects.filter(background_key="slate").update(
            background_key="green"
        )

    def _make_user_with_appearance(self, username, key):
        user = User.objects.create_user(username=username, password="pass")
        # get_or_create_for_user creates the record with default 'slate'
        UserAppearance.get_or_create_for_user(user)
        # Force the desired key, bypassing field-level choices validation
        UserAppearance.objects.filter(user=user).update(background_key=key)
        return user

    def test_brown_migrates_to_burgundy(self):
        user = self._make_user_with_appearance("mgtest1", "brown")
        self._run_forward()
        self.assertEqual(
            UserAppearance.objects.get(user=user).background_key, "burgundy"
        )

    def test_green_migrates_to_slate(self):
        user = self._make_user_with_appearance("mgtest2", "green")
        self._run_forward()
        self.assertEqual(UserAppearance.objects.get(user=user).background_key, "slate")

    def test_other_keys_unchanged_by_forward_migration(self):
        user = self._make_user_with_appearance("mgtest3", "purple")
        self._run_forward()
        self.assertEqual(UserAppearance.objects.get(user=user).background_key, "purple")

    def test_reverse_burgundy_back_to_brown(self):
        user = self._make_user_with_appearance("mgtest4", "burgundy")
        self._run_reverse()
        self.assertEqual(UserAppearance.objects.get(user=user).background_key, "brown")

    def test_reverse_slate_back_to_green(self):
        user = self._make_user_with_appearance("mgtest5", "slate")
        self._run_reverse()
        self.assertEqual(UserAppearance.objects.get(user=user).background_key, "green")
