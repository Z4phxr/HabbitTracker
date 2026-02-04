"""
Middleware for Rivio Application

Handles rate limiting exceptions and provides user-friendly error pages.
"""

from django.shortcuts import render
from django_ratelimit.exceptions import Ratelimited


def ratelimit_exception_handler(get_response):
    """
    Middleware to handle rate limit exceptions with a user-friendly response.
    
    When a user exceeds rate limits, show a proper error page instead of
    raising an exception.
    """
    def middleware(request):
        try:
            response = get_response(request)
            return response
        except Ratelimited:
            # Return 429 Too Many Requests with friendly message
            context = {
                'error_title': 'Too Many Requests',
                'error_message': 'You have made too many requests. Please wait a moment and try again.',
                'retry_after': '60 seconds',
            }
            response = render(request, 'error_ratelimit.html', context, status=429)
            response['Retry-After'] = '60'
            return response
    
    return middleware
