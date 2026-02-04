"""
Custom exception handler for Django REST Framework.

This handler wraps field-level validation errors into a single 'error' key
to maintain consistency with the expected API error response format.
"""

from rest_framework.views import exception_handler


def custom_exception_handler(exc, context):
    """
    Custom exception handler that wraps validation errors under an 'error' key.
    
    DRF default behavior returns field-level errors like:
    {'field_name': ['Error message']}
    
    This handler converts them to:
    {'error': 'field_name: Error message | other_field: Other error'}
    
    This ensures consistency with the expected API error format throughout the application.
    """
    # Call DRF's default exception handler first to get the standard error response
    response = exception_handler(exc, context)
    
    # Only modify 400 Bad Request responses (validation errors)
    if response is not None and response.status_code == 400:
        if isinstance(response.data, dict):
            # Check if this is already in the expected format (has 'error' key)
            if 'error' in response.data:
                return response
            
            # Convert field-level errors to a single error message
            errors = []
            for field, messages in response.data.items():
                if isinstance(messages, list):
                    # Handle list of error messages for a field
                    for message in messages:
                        # Extract the error string from ErrorDetail objects
                        error_msg = str(message)
                        if field != 'non_field_errors':
                            errors.append(f"{field}: {error_msg}")
                        else:
                            errors.append(error_msg)
                else:
                    # Handle single error message
                    error_msg = str(messages)
                    if field != 'non_field_errors':
                        errors.append(f"{field}: {error_msg}")
                    else:
                        errors.append(error_msg)
            
            # Join all errors into a single string
            if errors:
                response.data = {'error': ' | '.join(errors)}
            else:
                # Fallback if no errors were extracted
                response.data = {'error': 'Invalid request data'}
    
    return response
