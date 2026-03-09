# Changelog

All notable changes to Rivio will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).


## [1.0.1] - 2026-09-09

### Added
- Additional unit tests and coverage improvements:
  - Static JS assertions and CSRF-related tests for frontend integrations.
  - API edge-case tests for habit toggle endpoints and sleep-overlap handling.
  - Boundary tests for `SleepService` night-period logic.

### Fixed
- `habit/toggle`: fixed API version-check for toggle endpoint so requests hit the correct `/api/v1/` path.
- Test and fixture fixes (ensure `UserAppearance` fixtures exist and restore test assertions).

---

## [1.0.0] - 2026-02-04

### Added
- **Core Features**
  - Custom habit tracking with daily completion logging
  - Sleep quality tracking with start/end times and automatic overlap detection
  - Mood tracking with 0-10 scale and trend visualization
  - Multi-period views (day, week, month) for all tracking categories
  - Dynamic UI with color-coded progress indicators and gradient backgrounds
  - Dark mode support with persistent theme preferences

- **API & Authentication**
  - RESTful API v1 with `/api/v1/` prefix for future versioning
  - JWT authentication with token rotation and blacklisting (15-min access, 7-day refresh)
  - Interactive API documentation (Swagger UI, ReDoc, OpenAPI schema)
  - Comprehensive API endpoints for habits, sleep logs, and mood logs

- **Security Features**
  - Rate limiting: 5 auth attempts/min, 20 req/min (anonymous), 200 req/hour (authenticated)
  - CSRF protection with secure cookies
  - CORS headers configuration for cross-origin requests
  - Content Security Policy (CSP) implementation
  - HSTS (HTTP Strict Transport Security) headers
  - Secure session configuration with HTTP-only cookies

- **Performance Optimizations**
  - N+1 query elimination through `select_related` and `prefetch_related`
  - Batch operations for habit logs
  - Database connection pooling
  - Query optimization with indexes on frequently accessed fields
  - 94%+ query reduction in habit tracking views

- **Infrastructure**
  - Docker support with multi-stage Dockerfile
  - Docker Compose for development and production environments
  - PostgreSQL 15 support (production) with SQLite fallback (development)
  - Gunicorn WSGI server configuration
  - WhiteNoise for static file serving with compression
  - Railway deployment configuration
  - Environment-based configuration with django-environ

- **Testing & Quality**
  - 148 test cases with 85% code coverage
  - Unit tests for models, views, serializers, services
  - Security tests (JWT auth, rate limiting, CSRF)
  - Performance tests for query optimization
  - API endpoint tests with authentication scenarios

- **User Experience**
  - Timezone-aware architecture (UTC storage, local display)
  - User appearance preferences (theme, background, wallpaper)
  - Custom template tags for mood visualization
  - Responsive design with mobile support
  - Privacy policy and terms of service pages

### Security
- Implemented JWT token blacklisting on logout
- Added rate limiting to prevent brute force attacks
- Configured secure headers (HSTS, CSP, X-Frame-Options)
- Enabled CSRF protection on all state-changing operations
- Set secure cookie flags (HTTP-only, SameSite, Secure in production)

---

## Release Notes

**v1.0.0** is the first production-ready release of Rivio - a comprehensive habit, mood, and sleep tracking platform built with Django 5.2.11.

**Key Highlights:**
- Production-grade security with JWT authentication and rate limiting
- Performance-optimized backend with 94%+ query reduction
- RESTful API with interactive documentation
- Docker-ready with Railway deployment support
- 148 tests with 85% code coverage

**Deployment:**
https://rivio.up.railway.app

**API Versioning:**
All API endpoints use the `/api/v1/` prefix to support future backward-compatible changes.

---

[1.0.0]: https://github.com/Z4phxr/HabbitTracker/releases/tag/v1.0.0
[1.0.1]: https://github.com/Z4phxr/HabbitTracker/releases/tag/v1.0.1
