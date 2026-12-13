This is Incubyte's TDD kata: a full-stack event ticket booking app with a REST API, a React and Tailwind frontend, JWT auth, and admin and user roles.

Some rules affect how we work from the very start:

This chat counts. If you use it for the project, export it unedited into prompts/.
Commits matter. They expect visible red-green-refactor, plus an AI co-author trailer on every AI-assisted commit, such as Co-authored-by: Claude <AI@users.noreply.github.com>.
Start a new repo, with its first commit dated after you received the assessment.
You'll discuss it in an interview, so make sure you can explain every design choice.

These are the spec gaps and traps I'd settle early:

Admin accounts: the spec doesn't say how they're created. I'd use a seed script and never accept a role at registration.
Overselling: two people may book the last seat at once, so check and decrement seats in one atomic database operation.
Deleting events: decide what happens to existing bookings. I'd block deletion if any exist.
Money: store prices as integers (paise) and save the total on each booking.

My suggested stack is Node with TypeScript and Express, PostgreSQL with Prisma, Jest with Supertest, and React with Vite and Tailwind. A sensible build order is auth, events, search, booking, cancellation, then the frontend.

How would you like to start?
Plan the design and API first
Which backend stack do you want?
Python (FastAPI or Django)

I'd use FastAPI over Django. It's lighter for an API-only backend, and you'll have less framework behaviour to explain in the interview.

Stack and structure

FastAPI, SQLAlchemy 2.0, Alembic, PostgreSQL, PyJWT, pwdlib for password hashing, and pytest with pytest-cov.

backend/
  app/
    api/        # routes: HTTP only
    services/   # business rules
    models/     # database tables
    schemas/    # request and response validation
    core/       # config, security, errors
  tests/
frontend/
prompts/
README.md
Data model
Table	Fields
users	id, name, email (unique), password_hash, role (user/admin)
events	id, code (unique), name, venue, category, starts_at (with timezone), price_paise, seats_available (≥ 0)
bookings	id, user_id, event_id, tickets (≥ 1), total_paise, booked_at, status (confirmed/cancelled)
API

All paths start with /api. Everything except register and login needs a token.

Endpoint	Access	Success	Main errors
POST /auth/register	Public	201	409 email taken
POST /auth/login	Public	200 + token	401
GET /events	User	200, upcoming, soonest first	
GET /events/search	User	200	422 bad range
POST /events	Admin	201	409 duplicate code
PUT /events/{id}	Admin	200	404, 409 duplicate code
DELETE /events/{id}	Admin	204	404, 409 has bookings
POST /events/{id}/add-seats	Admin	200	404, 422
POST /events/{id}/book	User	201	404, 409 sold out or started, 422
GET /bookings/me	User	200, includes can_cancel	
POST /bookings/{id}/cancel	Owner	200	403, 404, 409

Any protected endpoint can also return 401, and admin endpoints return 403 to normal users.

Search takes name, venue, category, date_from, date_to, min_price and max_price. Filters combine with AND, and text matching is partial and case-insensitive.

Details to get right
Booking: run UPDATE events SET seats_available = seats_available - :n WHERE id = :id AND seats_available >= :n AND starts_at > :now, then insert the booking in the same transaction. If no row changes, reject it.
Cancelling: change the status only where it's still confirmed, so two requests can't return the seats twice.
Whole numbers: use StrictInt, because Pydantic's default mode accepts "2" and 2.0.
Time: require timezone-aware datetimes and compare in UTC.
TDD order
Register and login
Token and admin checks
Create, update and delete events
List and search
Booking, one rule at a time
Cancellation and My Bookings

For each behaviour, commit the failing test, then the code that passes it, then any refactor.

The next step is the project setup and your first failing test, test_register_creates_user. Shall we start there, or do you want to change anything in the design?

Planning

You shared the AI policy and said you wanted to rely on AI less.
The project is a ticket booking app with a React and Tailwind frontend, JWT login, and admin and user roles.
You went with Python (FastAPI). The data model, API list and build order were AI suggestions.

Setup (VS Code)

Step    What you did
Python    Checked the version: 3.13.1
Folders    Created ticket-booking/backend, with app and tests
Environment    Created .venv
Packages    Installed fastapi, uvicorn, pytest, httpx
Files    app/main.py, tests/test_auth.py, .gitignore

Problems you got past

Problem    Fix
python not found    Used py to create .venv
Install cancelled    Ran it again
.venv not loading from ticket-booking    Activated it, then moved into backend
Extra indent in the test    Lined it up
Git started on the whole Desktop    Removed that .git and started again in the project
Commit hadn't saved    Set your Git name and email, committed again

TDD progress

Stage    Result    Commit
Red    assert 404 == 201    ✅ test: register creates user
Green    1 passed    ⏳ Confirm with git log --oneline
Next test    Email returned, password hidden    ❌ Not started

What you can explain

404: the route didn't exist yet.
201: something was created.
Stub: the route passes the test but doesn't save a user yet.

this is what i did

Good progress. You have a real red-to-green cycle, you fixed the Git setup, and your three explanations are correct.

Before the next test

Run git log --oneline. If the passing code isn't there, commit it with a message like feat: add stub register endpoint.
If AI helped with a commit, it needs the co-author line. git commit --amend lets you add it to the latest one.
Export this chat, and any other session you used for the project, into prompts/.
From backend, run pip freeze > requirements.txt and commit it, so others can install your packages.

Your next test, written by you

Since you want to rely on AI less, here is only the behaviour: registering returns the user's email and never returns the password.

In tests/test_auth.py, write a test that:

sends a registration request
checks that the response contains the same email you sent
checks that password and password_hash are not in the response

Then run py -m pytest. It should fail on the email check. If it passes straight away or fails with a syntax error, something is off.

Once it fails for the right reason, commit it, then write the smallest code that makes it pass. You'll need a request model in main.py, so look up Pydantic's BaseModel in the FastAPI "Request Body" tutorial.

You don't need a database yet. A later test, "registering the same email twice returns 409", will force you to add one.

Paste your test and its output here if you want a review or get stuck.

import threading from typing import Optional import jwt from fastapi import Depends, FastAPI, HTTPException from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer from pwdlib import PasswordHash from pydantic import BaseModel
PASTED

main.py

You didn't include a question, so I've reviewed it against the spec and your TDD progress.

The big issues
It uses in-memory dicts. The spec says an in-memory database is not sufficient, and this is the most likely thing to get you rejected. You need SQLAlchemy with SQLite or PostgreSQL.
It's far ahead of your tests. Your last report showed one test passing, but this file has about ten endpoints. If you commit it in one go, the history won't show red-green-refactor. If an AI wrote any of it, that needs the co-author trailer and has to appear in your prompts. You'll also be asked to explain every line, so don't keep code you can't explain.

My suggestion: move this file out of the repo as reference material, and rebuild it one failing test at a time on a real database. The design is fine to follow. Rebuilding is what produces the commit history they want to see.

Spec gaps
Events have no code, category or starts_at, so these rules are missing:
unique event codes (409)
no booking past events
cancel only before the event starts
upcoming-only listing
search by category and date range
Bookings have no booked_at.
Search doesn't reject min_price > max_price.
Bugs and risks
update_event overwrites seats_available with the request value, which can corrupt the count after bookings exist. Keep seats changes in add-seats only.
create_event isn't under the lock, so two requests can get the same ID. A database makes this go away.
SECRET_KEY is hardcoded and tokens never expire. Read the key from an environment variable and add an exp claim.
Emails are plain str. Use EmailStr and lowercase them, otherwise A@x.com and a@x.com become two accounts.
A threading.Lock only protects a single process. With a database you'd use an atomic conditional UPDATE instead.
Everything is in one file. The kata asks for SOLID, so split it into routes, services and models.
What's good

StrictInt on tickets and seats, the admin_only dependency, role set on the server and never from the request, 401 vs 403 vs 409 used correctly, blocking deletion when bookings exist, and storing the total price on the booking.

Next

Go back to your pending test, where registration returns the email and no password. Then add the database with a test for duplicate-email 409, using SQLAlchemy and a fresh SQLite file per test run.

If you want, paste your next failing test and I'll review it. Or tell me what you wanted from this file, such as a review, a refactor plan, or help turning it into a test list.

import jwt from fastapi.testclient import TestClient from app.main import app, users, SECRET_KEY, create_admin client = TestClient(app) def register(email, password="secret123", **extra): return client.post("/api/auth/register", json={"name
PASTED

test_auth.py

You didn't include a question again, so here is a review of the tests against the spec.

What's good
The tests cover the main behaviours, including the security ones: test_register_ignores_role_field, 401 vs 403, and the ownership check on cancel.
Names say what they test, and the helpers (register, login, auth_header, book) keep the tests short.
Each test mostly checks one behaviour.
Problems to fix
Tests depend on the in-memory dicts. from app.main import users, create_admin and users["hash@example.com"]["password_hash"] will break as soon as you add a real database. Test behaviour through the API, and create admins through a fixture that inserts a row.
There's no isolation. State leaks between tests, so you made every email unique to avoid collisions. That is a workaround, and tests can pass or fail depending on order. Add a conftest.py with a fixture that creates a fresh SQLite file for each test and overrides FastAPI's database dependency, and reuse the same client and admin fixtures in every file.
Some helpers hide side effects. seats_left registers a user on every call, and make_event and admin_headers each call create_admin. Fixtures fix this.
One file holds everything. Split it into test_auth.py, test_events.py, test_search.py and test_bookings.py.
Some assertions are weak. The password test only checks "password" is absent, so check "password_hash" too. test_last_seat_cannot_be_booked_twice is sequential, so it doesn't prove atomicity. Once you're on a real database, add a test that fires two bookings for the last seat in parallel threads.
Spec rules with no test yet
Duplicate event code is rejected, on both create and update, and updating an event with its own code is allowed.
Booking a past event is rejected, and the seat count is unchanged after any rejected booking.
Cancelling is blocked once the event has started.
Search by category and date range, min_price > max_price returns 422, and the list shows upcoming events only.
A booking stores booked_at and the price at the time of booking, so a later price change must not alter old totals.
Update must not change seats.
Emails are case-insensitive, and an expired token returns 401.
A caution about the history

Last time you had one test passing. Now there are about 38 tests plus a full main.py. If you wrote them gradually with commits in between, great. If the code and tests were generated in bulk, whether by me or another tool, a one-shot commit will look wrong to reviewers, and the README must describe it accurately. The submission rules say undisclosed AI use is the problem, not AI use itself.

The safest route is to treat these files as a reference and rebuild them one test at a time against the database, committing red, then green, then refactor. Your fixtures and the missing-rule tests above give you a ready checklist.

Which would you rather do next: set up conftest.py with the database fixture, or start with the event-code uniqueness test? Share your attempt and I'll review it.