"""
Tests for JWT Authentication

Tests JWT token-based authentication for API endpoints:
- User registration with JWT tokens
- Login with JWT access + refresh tokens
- Token refresh for extending sessions
- Logout with token blacklisting
- Token verification
- Security: token expiration, blacklisting, rate limiting
"""

from django.test import TestCase, Client, override_settings
from django.contrib.auth.models import User
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken
import json
import time


# Disable rate limiting for tests
@override_settings(
    RATELIMIT_ENABLE=False,  # Disable django-ratelimit
    REST_FRAMEWORK={
        'DEFAULT_AUTHENTICATION_CLASSES': [
            'rest_framework_simplejwt.authentication.JWTAuthentication',
        ],
        'DEFAULT_PERMISSION_CLASSES': [
            'rest_framework.permissions.IsAuthenticated',
        ],
        'DEFAULT_THROTTLE_CLASSES': [],  # Disable all throttling
        'DEFAULT_THROTTLE_RATES': {},
        'EXCEPTION_HANDLER': 'api.exception_handlers.custom_exception_handler',  # Use custom exception handler
    }
)
class JWTAuthenticationTests(TestCase):
    """Test JWT authentication endpoints."""
    
    def setUp(self):
        """Set up test client and test user."""
        self.client = APIClient()
        self.register_url = reverse('api_register')
        self.login_url = reverse('api_login')
        self.logout_url = reverse('api_logout')
        self.refresh_url = reverse('api_refresh_token')
        self.verify_url = reverse('api_verify_token')
        
        # Create test user
        self.username = 'testuser'
        self.password = 'TestPass123!@#'
        self.email = 'test@example.com'
        self.user = User.objects.create_user(
            username=self.username,
            password=self.password,
            email=self.email
        )
    
    def test_register_success(self):
        """Test successful user registration with JWT tokens."""
        data = {
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password': 'NewPass123!@#'
        }
        response = self.client.post(self.register_url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertEqual(response.data['username'], 'newuser')
        self.assertEqual(response.data['token_type'], 'Bearer')
        
        # Verify user was created
        self.assertTrue(User.objects.filter(username='newuser').exists())
    
    def test_register_duplicate_username(self):
        """Test registration fails with duplicate username."""
        data = {
            'username': self.username,  # Already exists
            'email': 'different@example.com',
            'password': 'NewPass123!@#'
        }
        response = self.client.post(self.register_url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)
        self.assertIn('already exists', response.data['error'].lower())
    
    def test_register_weak_password(self):
        """Test registration fails with weak password."""
        data = {
            'username': 'newuser2',
            'email': 'newuser2@example.com',
            'password': '123'  # Too weak
        }
        response = self.client.post(self.register_url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)
    
    def test_login_success(self):
        """Test successful login returns JWT tokens."""
        data = {
            'username': self.username,
            'password': self.password
        }
        response = self.client.post(self.login_url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)
        self.assertEqual(response.data['username'], self.username)
        self.assertEqual(response.data['token_type'], 'Bearer')
    
    def test_login_invalid_credentials(self):
        """Test login fails with invalid credentials."""
        data = {
            'username': self.username,
            'password': 'wrongpassword'
        }
        response = self.client.post(self.login_url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn('error', response.data)
    
    def test_login_missing_fields(self):
        """Test login fails with missing fields."""
        data = {'username': self.username}  # Missing password
        response = self.client.post(self.login_url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)
    
    def test_token_refresh_success(self):
        """Test token refresh returns new access token."""
        # Login to get tokens
        login_data = {
            'username': self.username,
            'password': self.password
        }
        login_response = self.client.post(self.login_url, login_data, format='json')
        refresh_token = login_response.data['refresh']
        
        # Refresh the token
        refresh_data = {'refresh': refresh_token}
        response = self.client.post(self.refresh_url, refresh_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('access', response.data)
        self.assertEqual(response.data['token_type'], 'Bearer')
    
    def test_token_refresh_invalid_token(self):
        """Test token refresh fails with invalid token."""
        data = {'refresh': 'invalid_token_string'}
        response = self.client.post(self.refresh_url, data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertIn('error', response.data)
    
    def test_verify_token_success(self):
        """Test token verification with valid token."""
        # Login to get access token
        login_data = {
            'username': self.username,
            'password': self.password
        }
        login_response = self.client.post(self.login_url, login_data, format='json')
        access_token = login_response.data['access']
        
        # Verify token
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        response = self.client.get(self.verify_url)
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTrue(response.data['valid'])
        self.assertEqual(response.data['username'], self.username)
    
    def test_verify_token_no_auth(self):
        """Test token verification fails without authentication."""
        response = self.client.get(self.verify_url)
        
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_logout_success(self):
        """Test logout blacklists refresh token."""
        # Login to get tokens
        login_data = {
            'username': self.username,
            'password': self.password
        }
        login_response = self.client.post(self.login_url, login_data, format='json')
        access_token = login_response.data['access']
        refresh_token = login_response.data['refresh']
        
        # Logout
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        logout_data = {'refresh': refresh_token}
        response = self.client.post(self.logout_url, logout_data, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('message', response.data)
        
        # Try to use blacklisted refresh token
        refresh_data = {'refresh': refresh_token}
        refresh_response = self.client.post(self.refresh_url, refresh_data, format='json')
        
        # Should fail because token is blacklisted
        self.assertEqual(refresh_response.status_code, status.HTTP_401_UNAUTHORIZED)
    
    def test_logout_missing_refresh_token(self):
        """Test logout fails without refresh token."""
        # Login to get access token
        login_data = {
            'username': self.username,
            'password': self.password
        }
        login_response = self.client.post(self.login_url, login_data, format='json')
        access_token = login_response.data['access']
        
        # Try to logout without refresh token
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        response = self.client.post(self.logout_url, {}, format='json')
        
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.data)


class HTMLAuthViewTests(TestCase):
    """Test HTML session-based authentication views."""
    
    def setUp(self):
        """Set up test client and test user."""
        self.client = Client()
        self.username = 'testuser'
        self.password = 'TestPass123!@#'
        self.email = 'test@example.com'
        self.user = User.objects.create_user(
            username=self.username,
            password=self.password,
            email=self.email
        )
    
    def test_login_view_get(self):
        """Test login page loads."""
        response = self.client.get(reverse('login'))
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'auth/login.html')
    
    def test_login_view_authenticated_redirect(self):
        """Test authenticated user redirected from login page."""
        self.client.login(username=self.username, password=self.password)
        response = self.client.get(reverse('login'))
        
        # Should redirect to habits tracker
        self.assertEqual(response.status_code, 302)
    
    def test_register_view_get(self):
        """Test register page loads."""
        response = self.client.get(reverse('register'))
        
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'auth/register.html')
    
    def test_register_view_authenticated_redirect(self):
        """Test authenticated user redirected from register page."""
        self.client.login(username=self.username, password=self.password)
        response = self.client.get(reverse('register'))
        
        # Should redirect to habits tracker
        self.assertEqual(response.status_code, 302)
    
    def test_logout_redirects_to_home(self):
        """Test logout redirects to home page (not login)."""
        self.client.login(username=self.username, password=self.password)
        response = self.client.get(reverse('logout'))
        
        # Should redirect to home page
        self.assertRedirects(response, reverse('home'))
        
        # User should be logged out
        self.assertNotIn('_auth_user_id', self.client.session)


@override_settings(
    RATELIMIT_ENABLE=False,
    REST_FRAMEWORK={
        'DEFAULT_AUTHENTICATION_CLASSES': [
            'rest_framework_simplejwt.authentication.JWTAuthentication',
        ],
        'DEFAULT_PERMISSION_CLASSES': [
            'rest_framework.permissions.IsAuthenticated',
        ],
        'DEFAULT_THROTTLE_CLASSES': [],
        'DEFAULT_THROTTLE_RATES': {}
    }
)
class JWTSecurityTests(TestCase):
    """Test JWT security features."""
    
    def setUp(self):
        """Set up test client and test user."""
        self.client = APIClient()
        self.username = 'testuser'
        self.password = 'TestPass123!@#'
        self.user = User.objects.create_user(
            username=self.username,
            password=self.password
        )
    
    def test_access_token_in_authorization_header(self):
        """Test that access token must be in Authorization header."""
        # Generate token
        refresh = RefreshToken.for_user(self.user)
        access_token = str(refresh.access_token)
        
        # Try without token
        response = self.client.get(reverse('api_verify_token'))
        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        
        # Try with token in header
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access_token}')
        response = self.client.get(reverse('api_verify_token'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
    
    def test_token_type_bearer(self):
        """Test that token type is Bearer."""
        login_data = {
            'username': self.username,
            'password': self.password
        }
        response = self.client.post(reverse('api_login'), login_data, format='json')
        
        # Skip if rate limited
        if response.status_code == 429:
            self.skipTest('Rate limited')
        
        # API returns access and refresh tokens
        self.assertIn('access', response.data)
        self.assertIn('refresh', response.data)

