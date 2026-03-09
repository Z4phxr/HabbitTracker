"""
Web Authentication Views for Habit Tracker

Handles user login, registration, and logout for the web interface.
Uses Django's session authentication for web views.
Rate limiting applied to prevent brute force attacks.
"""

from django.contrib import messages
from django.contrib.auth import authenticate
from django.contrib.auth import login as auth_login
from django.contrib.auth import logout as auth_logout
from django.contrib.auth.models import User
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.shortcuts import redirect, render
from django.views.decorators.http import require_http_methods
from django_ratelimit.decorators import ratelimit

# Context processor now provides appearance settings globally


@require_http_methods(["GET", "POST"])
@ratelimit(key="ip", rate="5/m", method="POST", block=True)
def login_view(request):
    """
    Handle user login.

    Rate limited to 5 POST attempts per minute per IP to prevent brute force.

    GET: Display login form
    POST: Process login credentials
    """
    # If user is already logged in, redirect to dashboard
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username")
        password = request.POST.get("password")

        if not username or not password:
            messages.error(request, "Please provide both username and password.")
            return render(request, "auth/login.html", {})

        # Authenticate user
        user = authenticate(request, username=username, password=password)

        if user is not None:
            auth_login(request, user)
            # Redirect to next page if provided, otherwise to dashboard
            next_url = request.GET.get("next")
            if next_url:
                return redirect(next_url)
            return redirect("dashboard")
        else:
            messages.error(request, "Invalid username or password.")

    return render(request, "auth/login.html", {})


@require_http_methods(["GET", "POST"])
@ratelimit(key="ip", rate="5/m", method="POST", block=True)
def register_view(request):
    """
    Handle user registration.

    Rate limited to 5 POST attempts per minute per IP to prevent spam.

    GET: Display registration form
    POST: Process registration data
    """
    # If user is already logged in, redirect to dashboard
    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        username = request.POST.get("username")
        email = request.POST.get("email", "")
        password = request.POST.get("password")
        password_confirm = request.POST.get("password_confirm")

        # Validation
        if not username or not password or not email:
            messages.error(request, "Username, email, and password are required.")
            return render(
                request,
                "auth/register.html",
                {
                    "username": username,
                    "email": email,
                },
            )

        if password != password_confirm:
            messages.error(request, "Passwords do not match.")
            return render(
                request,
                "auth/register.html",
                {
                    "username": username,
                    "email": email,
                },
            )

        # Check if username exists
        if User.objects.filter(username=username).exists():
            messages.error(request, "Username already exists.")
            return render(
                request,
                "auth/register.html",
                {
                    "username": username,
                    "email": email,
                },
            )

        # Check if email exists (required field)
        if User.objects.filter(email=email).exists():
            messages.error(request, "Email already exists.")
            return render(
                request,
                "auth/register.html",
                {
                    "username": username,
                    "email": email,
                },
            )

        # Validate password strength
        try:
            validate_password(password)
        except ValidationError as e:
            for error in e.messages:
                messages.error(request, error)
            return render(
                request,
                "auth/register.html",
                {
                    "username": username,
                    "email": email,
                },
            )

        # Create user
        user = User.objects.create_user(
            username=username, email=email, password=password
        )

        # Log the user in automatically after registration
        auth_login(request, user)
        messages.success(request, "Account created successfully! Welcome to Rivio.")
        return redirect("dashboard")

    return render(request, "auth/register.html", {})


def logout_view(request):
    """
    Handle user logout.

    Logs out the user and redirects to home page instead of login page.
    """
    auth_logout(request)
    return redirect("home")  # Redirect to home page after logout
