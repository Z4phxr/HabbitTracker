"""Base utilities for Rivio."""
from datetime import date, datetime
from typing import Optional
from django.utils import timezone


# ===== Time utilities (timezone-aware) =====

def get_today() -> date:
    """
    Get today's date in the application's timezone.
    
    This should be used instead of date.today() throughout the application
    to ensure consistent behavior across different server timezones.
    
    Returns:
        date: Today's date in the TIME_ZONE configured in settings.py
    
    Example:
        >>> from base.utils import get_today
        >>> today = get_today()  # Always uses TIME_ZONE setting
    """
    return timezone.localdate()


def get_now() -> datetime:
    """
    Get current datetime in the application's timezone.
    
    This should be used instead of datetime.now() to ensure timezone awareness.
    
    Returns:
        datetime: Current datetime with timezone information
    
    Example:
        >>> from base.utils import get_now
        >>> now = get_now()  # Timezone-aware datetime
    """
    return timezone.now()


def to_local_date(dt: datetime) -> date:
    """
    Convert a timezone-aware datetime to a date in the application's timezone.
    
    Args:
        dt: Timezone-aware datetime object
    
    Returns:
        date: Date in the application's timezone
    
    Example:
        >>> dt = timezone.now()
        >>> local_date = to_local_date(dt)
    """
    # Ensure datetime is timezone-aware
    if timezone.is_naive(dt):
        dt = timezone.make_aware(dt)
    
    # Convert to local timezone
    local_dt = timezone.localtime(dt)
    return local_dt.date()


def parse_date_param(date_str: Optional[str], default_today: bool = True) -> date:
    """
    Parse a date string parameter (typically from request.GET).
    
    Args:
        date_str: Date string in 'YYYY-MM-DD' format, or None
        default_today: If True, return today when date_str is None or invalid
    
    Returns:
        date: Parsed date or today's date if parsing fails
    
    Example:
        >>> from base.utils import parse_date_param
        >>> # In a view:
        >>> date_param = request.GET.get('start_date')
        >>> selected_date = parse_date_param(date_param)
    """
    if not date_str:
        return get_today() if default_today else None
    
    try:
        return datetime.strptime(date_str, '%Y-%m-%d').date()
    except (ValueError, TypeError):
        return get_today() if default_today else None


# ===== UI utilities =====

# Theme configuration: maps theme keys to their image files and gradients
THEME_CONFIG = {
    'purple': {
        'name': 'Purple',
        'image': 'bg1.jpg',
        'gradient': 'linear-gradient(90deg, #b07fa5, #c29ab6)',
    },
    'blue': {
        'name': 'Blue',
        'image': 'bg2.jpg',
        'gradient': 'linear-gradient(90deg, #7c9bb2, #9ab1c4)',
    },
    'green': {
        'name': 'Green',
        'image': 'bg3.jpg',
        'gradient': 'linear-gradient(90deg, #5f7e5c, #7a9b74)',
    },
    'slate': {
        'name': 'Slate',
        'image': 'bg4.jpg',
        'gradient': 'linear-gradient(90deg, #4a6177, #6a7e94)',
    },
    'burgundy': {
        'name': 'Burgundy',
        'image': 'bg5.jpg',
        'gradient': 'linear-gradient(90deg, #8b4e58, #a6616d)',
    },
    'mauve': {
        'name': 'Mauve',
        'image': 'bg6.jpg',
        'gradient': 'linear-gradient(90deg, #9b6d8c, #b58da5)',
    },
    'sage': {
        'name': 'Sage',
        'image': 'bg7.jpg',
        'gradient': 'linear-gradient(90deg, #6f8b68, #90a88a)',
    },
    'tan': {
        'name': 'Tan',
        'image': 'bg8.jpg',
        'gradient': 'linear-gradient(90deg, #92775d, #aa947b)',
    },
}

DEFAULT_THEME_KEY = 'slate'


def get_theme_by_key(theme_key):
    """
    Get theme configuration by key.
    
    Args:
        theme_key: Theme identifier (e.g., 'green', 'purple')
        
    Returns:
        dict: Theme config with 'name', 'image', and 'gradient'
    """
    theme = THEME_CONFIG.get(theme_key)
    if not theme:
        theme = THEME_CONFIG[DEFAULT_THEME_KEY]
    return theme


def get_daily_theme_key():
    """
    Get theme key for daily rotation based on current date.
    
    Returns:
        str: Theme key for today
    """
    theme_keys = list(THEME_CONFIG.keys())
    index = get_index(len(theme_keys))
    return theme_keys[index]


def get_background():
    """
    Legacy function for backward compatibility.
    Returns background image and gradient for daily rotation.
    
    DEPRECATED: Use context processor instead for proper user preference support.
    """
    images = [f'bg{n}.jpg' for n in range(1, 9)]
    index = get_index(len(images))
    background_image = images[index]

    button_gradients = {
        'bg1.jpg': 'linear-gradient(90deg, #b07fa5, #c29ab6)',
        'bg2.jpg': 'linear-gradient(90deg, #7c9bb2, #9ab1c4)',
        'bg3.jpg': 'linear-gradient(90deg, #5f7e5c, #7a9b74)',
        'bg4.jpg': 'linear-gradient(90deg, #4a6177, #6a7e94)',
        'bg5.jpg': 'linear-gradient(90deg, #8e6e61, #a6897c)',
        'bg6.jpg': 'linear-gradient(90deg, #9b6d8c, #b58da5)',
        'bg7.jpg': 'linear-gradient(90deg, #6f8b68, #90a88a)',
        'bg8.jpg': 'linear-gradient(90deg, #92775d, #aa947b)',
    }

    button_gradient = button_gradients.get(background_image, 'linear-gradient(90deg, #007BFF, #4a90e2)')
    return background_image, button_gradient


def return_motto():
        HEADLINES = [
        "Let’s get started",
        "Today is a good day to grow",
        "Small steps, every day",
        "Build your routine",
        "Keep the streak alive",
        "Make today count",
        "You’re doing great",
        "Stay on track",
        "Progress starts now",
        "One habit at a time",
        "Consistency is key",
        "Let’s make progress",
        "Finish strong today",
        "Focus on what matters",
        "Keep going",
        "Show up for yourself",
        "You’ve got this",
        "Daily progress, daily power",
        "Discipline over motivation",
        "A better YOU starts today",
        "Memento vivente",
        "Memento mori"
    ]
        return HEADLINES[get_index(len(HEADLINES))]



def get_index(n=8):
    """
    Get deterministic index based on current date (timezone-aware).
    
    Uses timezone.now() instead of datetime.now() to respect TIME_ZONE setting.
    """
    now = timezone.now()
    x = now.day + now.month + now.year
    return x % n