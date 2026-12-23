# Social Media API

[![CI](https://github.com/fazliddinio/social-media-api/actions/workflows/ci.yml/badge.svg)](https://github.com/fazliddinio/social-media-api/actions/workflows/ci.yml)

The backend of a small social network: accounts, posts, follows, blocks, comments, likes, feeds and
notifications. Built with Django REST Framework, Postgres, Redis and Celery.

![Interactive API documentation](docs/api-docs.png)

## Run it

With Docker:

```bash
docker compose up --build
docker compose exec web python manage.py seed   # demo data, prints a login
```

Or with only [uv](https://docs.astral.sh/uv/), using SQLite and no Redis:

```bash
cp .env.example .env
uv sync
uv run python manage.py migrate
uv run python manage.py seed
uv run python manage.py runserver
```

Then open <http://localhost:8000/api/docs/>, log in, press **Authorize** and paste the access token.

## What it does

| Area | Features |
| --- | --- |
| Accounts | Register, log in, email verification, password reset, private accounts, deactivation |
| Posts | Text and up to 4 images, reposts, quotes, hashtags, mentions, three visibility levels |
| People | Follow, follow requests, block, suggestions from people you follow |
| Conversation | Comments with replies, likes on posts and comments |
| Feeds | Home, explore, by hashtag, trending hashtags |
| Notifications | In the app, plus a daily email digest |

All endpoints are under `/api/v1/` and described in the interactive docs.

## How it is built

```mermaid
flowchart LR
    client([Client]) --> web[Django REST Framework]
    web --> db[(Postgres)]
    web -->|cache, rate limits, queue| redis[(Redis)]
    redis --> worker[Celery worker]
    worker --> email[Email]
    worker -->|daily cleanup| db
```

```mermaid
erDiagram
    USER ||--o{ POST : writes
    USER ||--o{ FOLLOW : "follows / is followed"
    USER ||--o{ BLOCK : "blocks / is blocked"
    USER ||--o{ LIKE : gives
    USER ||--o{ NOTIFICATION : receives
    POST |o--o{ POST : "is shared as"
    POST ||--o{ COMMENT : has
    POST }o--o{ HASHTAG : uses
    POST |o--o{ LIKE : gets
    COMMENT |o--o{ COMMENT : "is replied to by"
    COMMENT |o--o{ LIKE : gets
```

Views handle HTTP, `services.py` holds every write, and querysets decide what each person can see.

### Decisions worth explaining

**One rule for who can see a post.** Visibility depends on the post, whether the account is private,
who follows whom, and blocks. All of it lives in
[`PostQuerySet.visible_to()`](apps/posts/models.py), and every endpoint starts there. A
[test](tests/test_posts.py) checks each combination against each endpoint.

**Counters that stay right under load.** Like and follower counts are stored, so reading them is
cheap. They change in the same transaction as the row they count, and only if that row was really
added or removed. [Tests with real threads](tests/test_concurrency.py) cover double taps, many people
liking at once, and two people following each other at the same moment, which would deadlock without
a fixed lock order.

**Actions that are safe to repeat.** Like, follow, repost and block use `PUT` and `DELETE`. A phone
that retries after losing its connection cannot undo what the first request did.

**The home feed is built when it is read.** Copying each post into every follower's feed makes reads
faster, but every block, deletion or privacy change then has to be cleaned out of many copies. At
this size, one indexed query is simpler and always correct.

**Pages that do not shift.** Timelines use cursors, so new posts arriving at the top do not cause
repeats further down.

**A fixed number of queries per page.** [Tests](tests/test_performance.py) fail if a list starts
running more queries as it grows.

**Uploaded photos are re-encoded.** This removes GPS coordinates and anything else hidden in the file.

**A password change ends every session.** Old access and refresh tokens stop working immediately.

## Tests

```bash
uv run pytest --cov
```

This uses SQLite, which skips the concurrency tests. To run everything, point it at Postgres:

```bash
DATABASE_URL=postgres://user:password@localhost:5432/postgres uv run pytest --cov
```

CI runs the suite on Postgres with Python 3.12, 3.13 and 3.14. It also checks that the API schema and
migrations are up to date, then starts the Docker stack and posts through it.

## Known limits

- Follower and like counts still include accounts that were later deactivated.
- Post search is a plain text match. A large site would need a full-text index.
- Notifications are fetched by the client. There is no push or WebSocket channel.
- Images are stored on the server's disk. In production, serve `MEDIA_ROOT` from your web server, or
  set Django's `STORAGES` to an object store.

## License

[MIT](LICENSE)
