"""
Template context tests.

Verifies that tracker pages render with the correct appearance context keys
injected by the context processor, and that log data is correctly shaped.
"""

import json

from django.contrib.auth.models import User
from django.test import Client, TestCase

from base.models import UserAppearance
from base.utils import THEME_CONFIG

TEST_PASSWORD = "TestPass123!"


class TrackerAppearanceContextTests(TestCase):
    """
    Assert appearance context keys are present on all tracker page responses.
    The context processor must inject background_image, button_gradient,
    theme_mode, and theme_key for every authenticated tracker request.
    """

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(username="ctxtest", password=TEST_PASSWORD)
        self.appearance = UserAppearance.get_or_create_for_user(self.user)
        self.appearance.background_mode = "fixed"
        self.appearance.background_key = "burgundy"
        self.appearance.save()
        self.client.login(username="ctxtest", password=TEST_PASSWORD)

    def _assert_appearance_keys(self, response):
        ctx = response.context
        for key in ("background_image", "button_gradient", "theme_mode", "theme_key"):
            self.assertIn(key, ctx, msg=f"Missing context key: {key}")
        self.assertIsNotNone(ctx["background_image"])
        self.assertIsNotNone(ctx["button_gradient"])

    # --- habits pages ---

    def test_habits_day_appearance_context(self):
        response = self.client.get("/track/habits/day/")
        self.assertEqual(response.status_code, 200)
        self._assert_appearance_keys(response)

    def test_habits_week_appearance_context(self):
        response = self.client.get("/track/habits/week/")
        self.assertEqual(response.status_code, 200)
        self._assert_appearance_keys(response)

    def test_habits_month_appearance_context(self):
        response = self.client.get("/track/habits/month/")
        self.assertEqual(response.status_code, 200)
        self._assert_appearance_keys(response)

    # --- sleep pages ---

    def test_sleep_day_appearance_context(self):
        response = self.client.get("/track/sleep/day/")
        self.assertEqual(response.status_code, 200)
        self._assert_appearance_keys(response)

    def test_sleep_week_appearance_context(self):
        response = self.client.get("/track/sleep/week/")
        self.assertEqual(response.status_code, 200)
        self._assert_appearance_keys(response)

    # --- theme reflection ---

    def test_fixed_theme_key_in_context_matches_saved_key(self):
        """theme_key in context must equal the user's saved background_key."""
        response = self.client.get("/track/habits/day/")
        self.assertEqual(response.context["theme_key"], "burgundy")
        self.assertEqual(response.context["theme_mode"], "fixed")

    def test_fixed_mode_background_image_matches_theme_config(self):
        """background_image in context must be the image for the selected key."""
        response = self.client.get("/track/habits/day/")
        expected = THEME_CONFIG["burgundy"]["image"]
        self.assertEqual(response.context["background_image"], expected)

    def test_switching_theme_key_changes_context(self):
        """Changing background_key is reflected immediately in next request."""
        self.appearance.background_key = "purple"
        self.appearance.save()
        response = self.client.get("/track/habits/week/")
        self.assertEqual(response.context["theme_key"], "purple")
        self.assertEqual(
            response.context["background_image"], THEME_CONFIG["purple"]["image"]
        )


class TrackerLogDictContextTests(TestCase):
    """
    Assert log_dict_json is present and valid in habits tracker responses.
    This data is used by tracker.js to initialise the logDict object.
    """

    def setUp(self):
        self.client = Client()
        self.user = User.objects.create_user(
            username="logdicttest", password=TEST_PASSWORD
        )
        self.client.login(username="logdicttest", password=TEST_PASSWORD)

    def test_log_dict_json_present_in_habits_day(self):
        response = self.client.get("/track/habits/day/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("log_dict_json", response.context)

    def test_log_dict_json_is_valid_json(self):
        response = self.client.get("/track/habits/day/")
        raw = response.context["log_dict_json"]
        try:
            data = json.loads(raw)
        except json.JSONDecodeError:
            self.fail(f"log_dict_json is not valid JSON: {raw!r}")
        self.assertIsInstance(data, dict)

    def test_log_dict_json_empty_when_no_habits_logged(self):
        """No habit logs → log_dict_json must be an empty JSON object."""
        response = self.client.get("/track/habits/day/")
        data = json.loads(response.context["log_dict_json"])
        self.assertEqual(data, {})

    def test_log_dict_json_contains_logged_habits(self):
        """Logged habits must appear in log_dict_json with key 'habit_id-date'."""
        from datetime import date

        from base.models import Habit, HabitLog

        habit = Habit.objects.create(user=self.user, name="Exercise")
        today = date.today()
        HabitLog.objects.create(habit=habit, date=today, completed=True)

        response = self.client.get(f"/track/habits/day/?start_date={today.isoformat()}")
        data = json.loads(response.context["log_dict_json"])
        expected_key = f"{habit.id}-{today.isoformat()}"
        self.assertIn(expected_key, data)
        self.assertTrue(data[expected_key])


class TrackerUnauthenticatedTests(TestCase):
    """Unauthenticated requests to tracker pages must redirect to login."""

    def test_habits_day_redirects_unauthenticated(self):
        response = self.client.get("/track/habits/day/")
        self.assertEqual(response.status_code, 302)
        self.assertIn("/login/", response["Location"])

    def test_sleep_day_redirects_unauthenticated(self):
        response = self.client.get("/track/sleep/day/")
        self.assertEqual(response.status_code, 302)

    def test_habits_week_redirects_unauthenticated(self):
        response = self.client.get("/track/habits/week/")
        self.assertEqual(response.status_code, 302)
