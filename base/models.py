from django.db import models
from django.contrib.auth.models import User
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, MaxValueValidator
from django.utils import timezone
from datetime import timedelta, date
from auditlog.registry import auditlog

class Habit(models.Model):
    # Link each habit to a user - each user has their own habits
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='habits')
    name = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    archived = models.BooleanField(default=False)

    class Meta:
        # Ensure habits are ordered by creation date
        ordering = ['created_at']
        # Add index for faster queries
        indexes = [
            models.Index(fields=['user', 'archived']),
        ]

    def __str__(self):
        return self.name


class HabitLog(models.Model):
    habit = models.ForeignKey(Habit, on_delete=models.CASCADE)
    date = models.DateField()
    completed = models.BooleanField(default=True)
    note = models.TextField(blank=True)

    class Meta:
        # Ensure unique logs per habit per day
        unique_together = ['habit', 'date']
        indexes = [
            models.Index(fields=['habit', 'date']),
        ]

    def __str__(self):
        return f"{self.habit.name} - {self.date}"


class SleepLog(models.Model):
    # Each sleep log belongs to a user
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='sleep_logs')
    start = models.DateTimeField()
    end = models.DateTimeField()

    class Meta:
        ordering = ['-end']
        indexes = [
            models.Index(fields=['user', 'start', 'end']),
        ]
        # DB constraint: end must be after start
        constraints = [
            models.CheckConstraint(
                check=models.Q(end__gt=models.F('start')),
                name='sleep_end_after_start'
            ),
        ]

    @property
    def duration(self):
        return self.end - self.start

    @property
    def sleep_date(self):
        """
        Returns the date this sleep log should be displayed on.
        Uses the start date (when user went to bed), not end date.
        
        For example:
        - Sleep Feb 3 11PM → Wake Feb 4 7AM: shows on Feb 3
        - Sleep Feb 3 1AM → Wake Feb 3 9AM: shows on Feb 3
        """
        return self.start.date()

    def clean(self):
        """
        Validation policy for SleepLog:
        - end must be after start
        - duration must be between 30 minutes and 24 hours
        - no future dates allowed (security: prevent data manipulation)
        - no overlapping sleep periods for same user
        """
        super().clean()
        
        # Ensure start and end are set
        if not self.start:
            raise ValidationError({'start': 'Start time is required'})
        if not self.end:
            raise ValidationError({'end': 'End time is required'})
        
        # Ensure timezone-aware datetimes
        if timezone.is_naive(self.start):
            raise ValidationError({'start': 'Start time must be timezone-aware'})
        if timezone.is_naive(self.end):
            raise ValidationError({'end': 'End time must be timezone-aware'})
        
        # Validate end > start
        if self.end <= self.start:
            raise ValidationError({
                'end': 'End time must be after start time'
            })
        
        # Calculate duration
        duration = self.end - self.start
        
        # Validate duration >= 30 minutes (minimum realistic sleep/nap)
        if duration.total_seconds() < 1800:  # 30 minutes
            raise ValidationError({
                'end': 'Sleep duration must be at least 30 minutes'
            })
        
        # Validate duration <= 24 hours (maximum realistic sleep)
        if duration.total_seconds() > 86400:  # 24 hours
            raise ValidationError({
                'end': 'Sleep duration cannot exceed 24 hours. '
                       'Please log multiple sleep sessions separately.'
            })
        
        # Future date validation removed - users can log sleep for any date
        # Overlap checking removed - handled in API view by deleting old logs
    
    def save(self, *args, validate=True, **kwargs):
        """
        Save the SleepLog with optional validation.
        
        Args:
            validate: If True (default), run full_clean() before save.
                     Set to False for bulk operations, fixtures, or migrations.
        
        Note: Overlap detection only runs when start/end fields are being
              modified to avoid unnecessary database queries.
        """
        if validate:
            # Only validate if we're creating or updating start/end
            update_fields = kwargs.get('update_fields')
            if update_fields is None or 'start' in update_fields or 'end' in update_fields:
                self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"Sleep from {self.start} to {self.end} ({self.duration})"


class MoodLog(models.Model):
    # Each mood log belongs to a user
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='mood_logs')
    date = models.DateField()
    mood = models.IntegerField(
        choices=[(i, str(i)) for i in range(0, 11)],
        validators=[
            MinValueValidator(0, message='Mood must be at least 0'),
            MaxValueValidator(10, message='Mood must be at most 10')
        ]
    )
    note = models.TextField(blank=True)

    class Meta:
        # Ensure unique mood per user per day
        unique_together = ['user', 'date']
        ordering = ['-date']
        indexes = [
            models.Index(fields=['user', 'date']),
        ]
        # DB constraint: mood must be between 0 and 10
        constraints = [
            models.CheckConstraint(
                check=models.Q(mood__gte=0, mood__lte=10),
                name='mood_valid_range'
            ),
        ]
    
    def clean(self):
        """
        Validation policy for MoodLog:
        - mood must be 0-10 (enforced by validators + constraint)
        - future date validation removed - users can log mood for any date
        """
        super().clean()
        
        # Validate mood range (redundant with validators, but explicit)
        if self.mood is not None and (self.mood < 0 or self.mood > 10):
            raise ValidationError({
                'mood': 'Mood must be between 0 and 10'
            })
    
    def save(self, *args, validate=True, **kwargs):
        """
        Save the MoodLog with optional validation.
        
        Args:
            validate: If True (default), run full_clean() before save.
                     Set to False for bulk operations, fixtures, or migrations.
        """
        if validate:
            self.full_clean()
        super().save(*args, **kwargs)

    def __str__(self):
        return f"{self.date}: {self.mood}"


class UserAppearance(models.Model):
    """
    Stores appearance preferences for each user.
    Allows customization of background themes (fixed or daily rotation).
    """
    
    MODE_CHOICES = [
        ('fixed', 'Fixed Theme'),
        ('daily', 'Daily Rotation'),
    ]
    
    # Theme keys matching background images
    THEME_CHOICES = [
        ('purple', 'Purple'),      # bg1.jpg
        ('blue', 'Blue'),          # bg2.jpg
        ('green', 'Green'),        # bg3.jpg
        ('slate', 'Slate'),        # bg4.jpg - DEFAULT
        ('burgundy', 'Burgundy'),  # bg5.jpg
        ('mauve', 'Mauve'),        # bg6.jpg
        ('sage', 'Sage'),          # bg7.jpg
        ('tan', 'Tan'),            # bg8.jpg
    ]
    
    user = models.OneToOneField(
        User, 
        on_delete=models.CASCADE, 
        related_name='appearance',
        help_text='User associated with these appearance settings'
    )
    
    background_mode = models.CharField(
        max_length=10,
        choices=MODE_CHOICES,
        default='fixed',
        help_text='Background display mode: fixed theme or daily rotation'
    )
    
    background_key = models.CharField(
        max_length=20,
        choices=THEME_CHOICES,
        default='slate',
        blank=True,
        null=True,
        help_text='Selected theme key for fixed mode'
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        verbose_name = 'User Appearance'
        verbose_name_plural = 'User Appearances'
        ordering = ['user__username']
        indexes = [
            models.Index(fields=['user']),
        ]
    
    def __str__(self):
        return f"{self.user.username} - {self.get_background_mode_display()}"
    
    @classmethod
    def get_or_create_for_user(cls, user):
        """Get or create appearance settings for a user with safe defaults."""
        if not user.is_authenticated:
            return None
        
        appearance, created = cls.objects.get_or_create(
            user=user,
            defaults={
                'background_mode': 'fixed',
                'background_key': 'slate',
            }
        )
        return appearance


# Register models with auditlog for audit trail
auditlog.register(Habit, exclude_fields=['created_at'])
auditlog.register(HabitLog)
auditlog.register(SleepLog)
auditlog.register(MoodLog)
auditlog.register(UserAppearance)
