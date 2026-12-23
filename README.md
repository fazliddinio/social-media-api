# Social Media REST API

A comprehensive, production-grade Social Media REST API (Twitter/Instagram hybrid) built with **Django** and **Django REST Framework**.

## Tech Stack

| Layer | Technology |
|-------|-----------|
| Framework | Django 5.x + Django REST Framework |
| Database | PostgreSQL 15 |
| Cache / Broker | Redis 7 |
| Async Tasks | Celery + Celery Beat |
| Auth | JWT (SimpleJWT with rotation + blacklisting) |
| Docs | drf-spectacular (OpenAPI 3 / Swagger / ReDoc) |
| Containers | Docker + Docker Compose |
| Tests | pytest + factory-boy + pytest-cov |

## Architecture

```
social-media-api/
├── config/                 # Project configuration
│   ├── settings/
│   │   ├── base.py         # Shared settings
│   │   ├── development.py  # Dev overrides (debug toolbar, console email)
│   │   └── production.py   # Prod overrides (S3, Sentry, security)
│   ├── urls.py             # Root URL routing with API versioning
│   ├── celery.py           # Celery app config
│   ├── wsgi.py / asgi.py
│   └── __init__.py
├── apps/
│   ├── users/              # Custom User model, JWT auth, profiles, blocks
│   ├── posts/              # Posts, media, reposts, quotes, replies
│   ├── follows/            # Follow system with pending requests
│   ├── likes/              # Generic likes (posts + comments via ContentType)
│   ├── comments/           # Threaded comments (max depth=2)
│   ├── feed/               # Personalized, explore, and hashtag feeds
│   ├── notifications/      # Real-time notifications with digest emails
│   ├── analytics/          # User analytics, post analytics, trending
│   └── core/               # Management commands (seed_data)
├── common/                 # Shared components
│   ├── pagination.py       # Standard, cursor, and limit-offset pagination
│   ├── permissions.py      # IsOwnerOrReadOnly, IsVerifiedUser, IsNotBlocked, etc.
│   ├── throttling.py       # Per-endpoint rate limits
│   ├── exceptions.py       # Custom exception handler + exception classes
│   ├── renderers.py        # Consistent API response envelope
│   ├── mixins.py           # UUIDMixin, TimestampMixin, SoftDeleteMixin
│   └── utils.py            # Sanitization, signed tokens, cache keys
├── tests/                  # Pytest test suite
│   ├── conftest.py         # Shared fixtures
│   ├── factories.py        # Factory Boy model factories
│   ├── test_auth/          # Registration, login, logout, password
│   ├── test_users/         # Profile CRUD, blocks
│   ├── test_posts/         # Posts, likes, comments, follows
│   └── test_feed/          # Feed algorithms
├── nginx/nginx.conf        # Production Nginx config
├── Dockerfile              # Multi-stage production build
├── docker-compose.yml      # Full local stack (web, db, redis, celery, beat)
├── requirements/
│   ├── base.txt
│   ├── development.txt
│   └── production.txt
├── pytest.ini
├── manage.py
└── .env.example
```

## Quick Start

### 1. Clone & configure

```bash
git clone <repo-url> && cd social-media-api
cp .env.example .env
# Edit .env with your secrets (SECRET_KEY, DB credentials, etc.)
```

### 2. Run with Docker (recommended)

```bash
docker-compose up --build -d
docker-compose exec web python manage.py migrate
docker-compose exec web python manage.py createsuperuser
docker-compose exec web python manage.py seed_data  # 50 users, 500 posts
```

### 3. Run locally (without Docker)

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements/development.txt

# Start PostgreSQL and Redis (brew services, or use Docker for just DBs)
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

### 4. Run tests

```bash
pytest                          # Run all tests
pytest -x                       # Stop on first failure
pytest -m "not slow"            # Skip slow tests
pytest --cov=apps --cov-report=html  # Coverage report
```

## API Endpoints

All endpoints are prefixed with `/api/v1/`.

### Authentication

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/auth/register/` | Register a new account |
| POST | `/auth/login/` | Login (returns JWT tokens) |
| POST | `/auth/token/refresh/` | Refresh access token |
| POST | `/auth/logout/` | Logout (blacklists refresh token) |
| POST | `/auth/password/change/` | Change password |
| POST | `/auth/password/reset/` | Request password reset email |
| POST | `/auth/password/reset/confirm/` | Confirm password reset |
| POST | `/auth/email/verify/` | Verify email address |

### Users

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/users/` | List users (paginated) |
| GET | `/users/{username}/` | Get user profile |
| PATCH | `/users/{username}/` | Update own profile |
| POST | `/users/{username}/upload_avatar/` | Upload avatar |
| GET | `/users/{username}/posts/` | User's posts timeline |
| GET | `/users/{username}/liked-posts/` | User's liked posts |
| GET | `/users/{username}/media-posts/` | User's media posts |

### Posts

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/posts/` | List public posts |
| POST | `/posts/` | Create a post |
| GET | `/posts/{id}/` | Get post details |
| PATCH | `/posts/{id}/` | Update own post |
| DELETE | `/posts/{id}/` | Soft-delete own post |
| GET | `/posts/{id}/replies/` | Get threaded replies |
| POST | `/posts/{id}/repost/` | Repost (retweet) |
| POST | `/posts/{id}/quote/` | Quote repost with commentary |
| POST | `/posts/{id}/like/` | Toggle like on post |
| GET | `/posts/{id}/likes/` | List users who liked |
| GET | `/posts/{id}/comments/` | List comments on post |
| POST | `/posts/{id}/comments/` | Create comment on post |

### Comments

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/comments/{id}/` | Get comment details |
| DELETE | `/comments/{id}/` | Soft-delete own comment |
| POST | `/comments/{id}/replies/` | Reply to a comment |
| POST | `/comments/{id}/like/` | Toggle like on comment |

### Follows

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/users/{username}/follow/` | Follow a user |
| DELETE | `/users/{username}/follow/` | Unfollow a user |
| GET | `/users/{username}/followers/` | List followers |
| GET | `/users/{username}/following/` | List following |
| GET | `/users/{username}/follow-requests/` | Pending follow requests |
| POST | `/users/{username}/follow-requests/{id}/accept/` | Accept request |
| POST | `/users/{username}/follow-requests/{id}/reject/` | Reject request |
| GET | `/users/{username}/follow-suggestions/` | Friend-of-friend suggestions |

### Feed

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/feed/` | Personalized feed (scored + ranked) |
| GET | `/feed/explore/` | Explore / trending posts |
| GET | `/feed/hashtag/{tag}/` | Posts with a specific hashtag |

### Notifications

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/notifications/` | List notifications (paginated) |
| POST | `/notifications/{id}/read/` | Mark notification as read |
| POST | `/notifications/read-all/` | Mark all as read |
| GET | `/notifications/unread-count/` | Get unread count (cached) |

### Analytics

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/analytics/me/` | Personal account analytics |
| GET | `/analytics/posts/{id}/` | Post engagement analytics |
| GET | `/analytics/trending/hashtags/` | Trending hashtags |

### API Documentation

| URL | Description |
|-----|-------------|
| `/api/docs/` | Swagger UI (interactive) |
| `/api/redoc/` | ReDoc (reference docs) |
| `/api/schema/` | Raw OpenAPI 3 schema (JSON) |

## Environment Variables

See [.env.example](.env.example) for all required variables:

| Variable | Description | Default |
|----------|-------------|---------|
| `SECRET_KEY` | Django secret key | — |
| `DEBUG` | Debug mode | `False` |
| `DATABASE_URL` | PostgreSQL connection string | — |
| `REDIS_URL` | Redis connection string | `redis://localhost:6379/0` |
| `ALLOWED_HOSTS` | Comma-separated host list | `localhost` |
| `CORS_ALLOWED_ORIGINS` | Comma-separated CORS origins | — |
| `AWS_STORAGE_BUCKET_NAME` | S3 bucket for media (prod) | — |

## Key Design Decisions

1. **UUID Primary Keys** — All models use UUID4 PKs to prevent enumeration attacks and simplify distributed systems.

2. **Denormalized Counters** — `like_count`, `followers_count`, etc. are stored on models and updated atomically with `F()` expressions, avoiding expensive `COUNT(*)` JOINs on every request.

3. **Soft Deletes** — Posts and comments use `is_deleted` + `deleted_at` instead of hard deletes, preserving data integrity and enabling recovery.

4. **Generic Relations for Likes** — A single `Like` model works for both posts and comments via Django's `ContentType` framework.

5. **Dual Feed Strategy** — Pull model (scored query) for most users, fan-out on write (Redis sorted sets) for high-traffic scenarios.

6. **Consistent API Envelope** — All responses wrapped in `{success: bool, data/error: ..., meta: ...}` via custom renderer.

7. **JWT with Rotation** — Access tokens (15min TTL) + refresh tokens (7d) with single-use rotation and blacklisting on logout.

## Seed Data

```bash
python manage.py seed_data                 # 50 users, 500 posts
python manage.py seed_data --users 100     # Custom user count
python manage.py seed_data --posts 1000    # Custom post count
python manage.py seed_data --flush         # Clear data first
```

Demo login after seeding: `demo0@example.com` / `demopass123`

## License

MIT
