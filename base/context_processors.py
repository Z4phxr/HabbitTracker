"""
Context processors for Rivio.
Makes appearance settings available globally to all templates.
"""
from base.utils import THEME_CONFIG, DEFAULT_THEME_KEY, get_theme_by_key, get_daily_theme_key


def appearance_context(request):
    """
    Add appearance settings to template context for all requests.
    
    Provides:
        - background_image: Image filename for body background
        - button_gradient: CSS gradient string for buttons
        - theme_key: Current theme key
        - theme_mode: 'fixed' or 'daily'
        - all_themes: List of all available themes for settings UI
    
    For authenticated users: respects user's appearance preferences
    For anonymous users: uses fixed default green theme
    """
    
    # Default values for anonymous users or error cases
    theme_key = DEFAULT_THEME_KEY
    theme_mode = 'fixed'
    
    # Get user preference if authenticated
    # Check hasattr first to handle cases where auth middleware hasn't run yet
    if hasattr(request, 'user') and request.user.is_authenticated:
        try:
            from base.models import UserAppearance
            appearance = UserAppearance.get_or_create_for_user(request.user)
            
            if appearance:
                theme_mode = appearance.background_mode
                
                if theme_mode == 'daily':
                    # Daily rotation: get theme based on date
                    theme_key = get_daily_theme_key()
                else:
                    # Fixed: use stored preference
                    theme_key = appearance.background_key or DEFAULT_THEME_KEY
        except Exception:
            # Fallback to default if any error occurs
            pass
    
    # Get theme configuration
    theme = get_theme_by_key(theme_key)
    
    # Prepare all themes for settings UI
    all_themes = [
        {
            'key': key,
            'name': config['name'],
            'gradient': config['gradient'],
        }
        for key, config in THEME_CONFIG.items()
    ]
    
    return {
        'background_image': theme['image'],
        'button_gradient': theme['gradient'],
        'theme_key': theme_key,
        'theme_mode': theme_mode,
        'all_themes': all_themes,
    }
