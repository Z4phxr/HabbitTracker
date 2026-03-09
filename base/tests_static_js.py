"""
Static JS content tests.

Catches regressions where tracker.js drifts from the backend API
(wrong path, missing CSRF header, removed helper functions).
No browser or server needed.
"""

import os
import re

from django.conf import settings
from django.test import TestCase

JS_PATH = os.path.join(settings.BASE_DIR, "base", "static", "tracker.js")


class TrackerJSContentTests(TestCase):
    """Assert tracker.js contains correct API paths and security headers."""

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        with open(JS_PATH, "r", encoding="utf-8") as f:
            cls.js = f.read()

    def test_toggle_api_path_is_versioned(self):
        """fetch() must call the /api/v1/ versioned toggle endpoint."""
        self.assertIn("/api/v1/habits/toggle/", self.js)

    def test_no_unversioned_habits_toggle_call(self):
        """fetch() must never call /habits/toggle/ without the /api/v1/ prefix."""
        bad = re.findall(
            r'fetch\s*\(\s*["\'](?!/api/v1/)[^"\']*habits/toggle/', self.js
        )
        self.assertEqual(
            bad, [], msg="Found fetch() to habits/toggle without /api/v1/ prefix"
        )

    def test_csrf_header_present(self):
        """X-CSRFToken header must be included in every fetch call."""
        self.assertIn("X-CSRFToken", self.js)

    def test_get_cookie_helper_defined(self):
        """getCookie() must be defined for CSRF token fallback from cookie."""
        self.assertIn("getCookie", self.js)

    def test_csrf_read_from_dom_or_cookie(self):
        """CSRF token must be read from DOM input or cookie, not hardcoded."""
        self.assertIn("csrfmiddlewaretoken", self.js)
        self.assertIn("csrftoken", self.js)

    def test_set_log_dict_exported(self):
        """setLogDict must be exported so templates can initialise logDict."""
        self.assertIn("setLogDict", self.js)

    def test_tracker_app_namespace_on_window(self):
        """trackerApp must be attached to window for global template access."""
        self.assertIn("window.trackerApp", self.js)

    def test_toggle_uses_post_method(self):
        """Toggle fetch calls must use POST method."""
        self.assertIn('"POST"', self.js)

    def test_content_type_json_set(self):
        """Fetch calls must declare Content-Type: application/json."""
        self.assertIn('"Content-Type"', self.js)
        self.assertIn('"application/json"', self.js)

    def test_navigate_to_function_defined(self):
        """navigateTo() must exist for date navigation."""
        self.assertIn("function navigateTo", self.js)

    def test_navigate_to_day_view_function_defined(self):
        """navigateToDayView() must exist for drilling into day view."""
        self.assertIn("function navigateToDayView", self.js)

    def test_log_dict_initialised_as_object(self):
        """logDict must be initialised as an empty object, not null/undefined."""
        self.assertIn("logDict = {}", self.js)
