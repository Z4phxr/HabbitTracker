"""
Appearance settings model for Rivio.
Allows users to customize background themes.
"""
from django.db import models
from django.contrib.auth.models import User


class UserAppearance(models.Model):
    """
    Stores appearance preferences for each user.
    
    Fields:
        user: OneToOne link to Django User
        background_mode: 'fixed' or 'daily' rotation
        background_key: Theme key for fixed mode (e.g., 'green', 'purple')
    """
    
    MODE_CHOICES = [
        ('fixed', 'Fixed Theme'),
        ('daily', 'Daily Rotation'),
    ]
    
    # Available theme keys matching background images
    THEME_CHOICES = [
        ('purple', 'Purple'),      # bg1.jpg
        ('blue', 'Blue'),          # bg2.jpg
        ('green', 'Green'),        # bg3.jpg - DEFAULT
        ('slate', 'Slate'),        # bg4.jpg
        ('brown', 'Brown'),        # bg5.jpg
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
        default='green',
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
    
    def __str__(self):
        return f"{self.user.username} - {self.get_background_mode_display()}"
    
    @classmethod
    def get_or_create_for_user(cls, user):
        """
        Get or create appearance settings for a user with safe defaults.
        
        Args:
            user: Django User instance
            
        Returns:
            UserAppearance instance
        """
        if not user.is_authenticated:
            return None
        
        appearance, created = cls.objects.get_or_create(
            user=user,
            defaults={
                'background_mode': 'fixed',
                'background_key': 'green',
            }
        )
        return appearance
