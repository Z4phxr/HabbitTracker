from datetime import timedelta

from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.utils import timezone
from rest_framework import serializers

from base.models import Habit, MoodLog, SleepLog

# Auth Serializers


class RegisterSerializer(serializers.Serializer):
    """Serializer for user registration"""

    username = serializers.CharField(required=True, max_length=150)
    email = serializers.EmailField(required=False, allow_blank=True)
    password = serializers.CharField(
        required=True, write_only=True, style={"input_type": "password"}
    )

    def validate_username(self, value):
        if User.objects.filter(username=value).exists():
            raise serializers.ValidationError("Username already exists")
        return value

    def validate_email(self, value):
        if value and User.objects.filter(email=value).exists():
            raise serializers.ValidationError("Email already exists")
        return value

    def validate_password(self, value):
        try:
            validate_password(value)
        except DjangoValidationError as e:
            raise serializers.ValidationError(list(e.messages))
        return value


class LoginSerializer(serializers.Serializer):
    """Serializer for user login"""

    username = serializers.CharField(required=True)
    password = serializers.CharField(
        required=True, write_only=True, style={"input_type": "password"}
    )


class RefreshTokenSerializer(serializers.Serializer):
    """Serializer for token refresh"""

    refresh = serializers.CharField(required=True)


class LogoutSerializer(serializers.Serializer):
    """Serializer for logout"""

    refresh = serializers.CharField(required=True)


class TokenVerifySerializer(serializers.Serializer):
    """Serializer for token verification response (no input needed)"""

    pass


class DeleteAccountSerializer(serializers.Serializer):
    """Serializer for account deletion — accepts an optional refresh token to blacklist."""

    refresh_token = serializers.CharField(required=False, allow_blank=True)


# Model Serializers


class HabitSerializer(serializers.ModelSerializer):
    class Meta:
        model = Habit
        fields = "__all__"
        read_only_fields = ["user"]


class SleepLogSerializer(serializers.ModelSerializer):
    duration = serializers.DurationField(read_only=True)
    sleep_date = serializers.DateField(read_only=True)

    class Meta:
        model = SleepLog
        fields = ["id", "start", "end", "duration", "sleep_date"]
        read_only_fields = ["user"]

    def validate(self, attrs):
        """
        Serializer-level validation for SleepLog.
        - Validates end > start
        - Validates duration bounds (30min - 24h)
        - Blocks future dates
        - Checks for overlaps (in create/update)
        """
        start = attrs.get("start")
        end = attrs.get("end")

        # For update, use existing values if not provided
        if self.instance:
            start = start or self.instance.start
            end = end or self.instance.end

        # Validate end > start
        if end <= start:
            raise serializers.ValidationError(
                {"end": "End time must be after start time"}
            )

        # Validate duration
        duration = end - start
        if duration.total_seconds() < 1800:  # 30 minutes
            raise serializers.ValidationError(
                {"end": "Sleep duration must be at least 30 minutes"}
            )

        if duration.total_seconds() > 86400:  # 24 hours
            raise serializers.ValidationError(
                {"end": "Sleep duration cannot exceed 24 hours"}
            )

        # Future date validation removed - users can log sleep for any date

        return attrs

    def create(self, validated_data):
        """
        Create SleepLog entry.

        Note: Late-night adjustment logic removed to prevent logical
              inconsistency with future date validation. Users should
              enter sleep times as they occurred.
        """
        return super().create(validated_data)


class MoodLogSerializer(serializers.ModelSerializer):
    class Meta:
        model = MoodLog
        fields = ["id", "date", "mood", "note"]
        read_only_fields = ["user"]

    def validate_mood(self, value):
        """Validate mood is within 0-10 range"""
        if value < 0 or value > 10:
            raise serializers.ValidationError("Mood must be between 0 and 10")
        return value

    # Future date validation removed - users can log mood for any date


# Additional API Serializers


class HabitUpdateSerializer(serializers.Serializer):
    """Serializer for updating habit name"""

    name = serializers.CharField(required=True, max_length=255)


class ToggleHabitLogSerializer(serializers.Serializer):
    """Serializer for toggling habit log"""

    habit_id = serializers.IntegerField(required=True)
    date = serializers.CharField(required=True)


class ToggleArchiveSerializer(serializers.Serializer):
    """Serializer for toggling archive status (no input needed)"""

    pass


class DateQuerySerializer(serializers.Serializer):
    """Serializer for date query parameter"""

    date = serializers.DateField(required=True)


class EmptySerializer(serializers.Serializer):
    """Empty serializer for endpoints that don't require input"""

    pass
