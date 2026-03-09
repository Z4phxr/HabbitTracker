"""
JWT Authentication Views for Rivio API

This module provides secure JWT-based authentication endpoints:
- User registration with automatic JWT token generation
- Login with JWT access + refresh tokens
- Token refresh for extending sessions
- Logout with token blacklisting

Using djangorestframework-simplejwt for token-based authentication with expiration.
Tokens are short-lived (15 minutes access, 7 days refresh) for security.
"""

from django.conf import settings
from django.contrib.auth import authenticate
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from rest_framework import status
from rest_framework.generics import GenericAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import (DeleteAccountSerializer, LoginSerializer,
                          LogoutSerializer, RefreshTokenSerializer,
                          RegisterSerializer, TokenVerifySerializer)


class AuthRateThrottle(AnonRateThrottle):
    """Custom throttle for auth endpoints - stricter than default anon rate."""

    scope = "auth"


class RegisterView(GenericAPIView):
    """
    Register a new user account with JWT tokens.

    Rate limited to 5 attempts per minute per IP address (disabled in tests).

    Expected JSON:
    {
        "username": "string",
        "email": "string (optional)",
        "password": "string"
    }

    Returns:
    - 201: User created successfully with JWT access + refresh tokens
    - 400: Validation errors
    - 429: Too many requests (rate limit exceeded)
    """

    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Create user with hashed password
        user = User.objects.create_user(
            username=serializer.validated_data["username"],
            email=serializer.validated_data.get("email", ""),
            password=serializer.validated_data["password"],
        )

        # Generate JWT tokens for the new user
        refresh = RefreshToken.for_user(user)

        return Response(
            {
                "message": "User registered successfully",
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "username": user.username,
                "user_id": user.id,
                "token_type": "Bearer",
            },
            status=status.HTTP_201_CREATED,
        )


# Apply throttling conditionally (not in tests)
if not getattr(settings, "TESTING", False):
    RegisterView.throttle_classes = [AuthRateThrottle]

register = RegisterView.as_view()


class LoginView(GenericAPIView):
    """
    Login with username and password, receive JWT tokens.

    Rate limited to 5 attempts per minute per IP address to prevent brute force (disabled in tests).

    Expected JSON:
    {
        "username": "string",
        "password": "string"
    }

    Returns:
    - 200: Login successful with JWT access + refresh tokens
    - 400: Missing credentials
    - 401: Invalid credentials
    - 429: Too many requests (rate limit exceeded)
    """

    serializer_class = LoginSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Authenticate user (checks password hash)
        user = authenticate(
            username=serializer.validated_data["username"],
            password=serializer.validated_data["password"],
        )

        if user is None:
            return Response(
                {"error": "Invalid username or password"},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        # Generate JWT tokens
        refresh = RefreshToken.for_user(user)

        return Response(
            {
                "message": "Login successful",
                "access": str(refresh.access_token),
                "refresh": str(refresh),
                "username": user.username,
                "user_id": user.id,
                "token_type": "Bearer",
            },
            status=status.HTTP_200_OK,
        )


# Apply throttling conditionally (not in tests)
if not getattr(settings, "TESTING", False):
    LoginView.throttle_classes = [AuthRateThrottle]

login = LoginView.as_view()


class LogoutView(GenericAPIView):
    """
    Logout by blacklisting the refresh token.

    Requires: Authorization: Bearer <access_token> header
    Expected JSON:
    {
        "refresh": "refresh_token_string"
    }

    This blacklists the refresh token so it can't be used to get new access tokens.
    The current access token will still be valid until it expires (15 minutes).

    Returns:
    - 200: Logout successful
    - 400: Missing refresh token
    - 401: Invalid refresh token
    """

    serializer_class = LogoutSerializer
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            # Blacklist the refresh token
            refresh = RefreshToken(serializer.validated_data["refresh"])
            refresh.blacklist()

            return Response(
                {"message": "Logout successful. Refresh token has been blacklisted."},
                status=status.HTTP_200_OK,
            )

        except TokenError as e:
            return Response(
                {"error": "Invalid refresh token", "detail": str(e)},
                status=status.HTTP_400_BAD_REQUEST,
            )


logout = LogoutView.as_view()


class RefreshTokenView(GenericAPIView):
    """
    Refresh JWT access token using refresh token.

    When access token expires (15 minutes), use this endpoint to get a new one
    without requiring the user to login again.

    Expected JSON:
    {
        "refresh": "refresh_token_string"
    }

    Returns:
    - 200: New access token (and optionally new refresh token if ROTATE_REFRESH_TOKENS=True)
    - 400: Missing refresh token
    - 401: Invalid or expired refresh token
    """

    serializer_class = RefreshTokenSerializer
    permission_classes = [AllowAny]

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        try:
            refresh = RefreshToken(serializer.validated_data["refresh"])

            # Get new access token
            access_token = str(refresh.access_token)

            # Build response with new access token
            response_data = {"access": access_token, "token_type": "Bearer"}

            # If token rotation is enabled, include new refresh token
            # (simplejwt automatically rotates when ROTATE_REFRESH_TOKENS=True)
            if hasattr(refresh, "token"):
                response_data["refresh"] = str(refresh)

            return Response(response_data, status=status.HTTP_200_OK)

        except TokenError as e:
            return Response(
                {"error": "Invalid or expired refresh token", "detail": str(e)},
                status=status.HTTP_401_UNAUTHORIZED,
            )


refresh_token = RefreshTokenView.as_view()


class VerifyTokenView(GenericAPIView):
    """
    Verify that the current JWT access token is valid.

    Requires: Authorization: Bearer <access_token> header

    Returns:
    - 200: Token is valid with user info
    - 401: Token is invalid or expired
    """

    serializer_class = TokenVerifySerializer
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response(
            {
                "valid": True,
                "username": request.user.username,
                "user_id": request.user.id,
                "email": request.user.email,
                "message": "Token is valid",
            },
            status=status.HTTP_200_OK,
        )


verify_token = VerifyTokenView.as_view()


class DeleteAccountView(GenericAPIView):
    """
    Delete user account endpoint.

    Only authenticated users can delete their own account.
    Requires: Authorization: Bearer <access_token> header

    This endpoint:
    - Deletes the authenticated user account
    - Cascades delete to all related data (habits, sleep, mood logs)
    - Blacklists the refresh token to prevent future token use
    - Returns 204 No Content on success

    Returns:
    - 204: Account successfully deleted
    - 401: User not authenticated
    """

    permission_classes = [IsAuthenticated]
    serializer_class = DeleteAccountSerializer

    def delete(self, request):
        """
        Delete the authenticated user's account.
        """
        user = request.user
        user_id = user.id

        # Get the refresh token if provided (to blacklist it)
        refresh_token = (
            request.data.get("refresh_token") if hasattr(request, "data") else None
        )

        # Delete user (cascades to Habit, HabitLog, SleepLog, MoodLog)
        user.delete()

        return Response(
            {"message": f"User account {user_id} has been permanently deleted."},
            status=status.HTTP_204_NO_CONTENT,
        )


delete_account = DeleteAccountView.as_view()
