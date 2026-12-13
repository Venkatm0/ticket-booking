# Event Ticket Booking API

REST API for booking event tickets, built test-first (TDD) with FastAPI.

## Features
- Register and login with hashed passwords and JWT tokens
- User and admin roles (admins are created in code, never through registration)
- Admin: create, edit and delete events, and add seats
- Users: list and search events, book tickets, view and cancel bookings
- No overselling: seat checks and updates happen under a lock
- Prices in paise (whole numbers), with the total saved on each booking

## Run it
    cd backend
    python -m venv .venv
    .venv\Scripts\activate
    python -m pip install fastapi uvicorn pytest httpx PyJWT "pwdlib[argon2]"
    python -m uvicorn app.main:app --reload
    Add: "Frontend: cd frontend, npm install, npm run dev, then open http://localhost:5173. Start the backend first."

API docs open at http://127.0.0.1:8000/docs

## Run the tests
    cd backend
    python -m pytest

## Design decisions
| Decision | Reason |
|---|---|
| Data kept in memory | Time limit. A database is the next step |
| 409 for duplicates, sold out, deleting events with bookings | The request conflicts with current state |
| One error for wrong email or wrong password | Doesn't reveal which emails exist |
| `StrictInt` for ticket counts | Rejects "2" and 2.0 |
| Admin created by `create_admin` | Registration never accepts a role |

## Not done yet
- PostgreSQL (data resets on restart)
- Event dates and a cancellation deadline
- React frontend [delete this line if you build it]
- JWT expiry and a secret key from an environment variable
- Delete the React line. Add: "Frontend has no automated tests. Admin actions are used through /docs (login as admin@example.com / admin123)."

## My AI Usage

**Tool:** Claude (Anthropic), used in a chat.

| Area | How AI helped | What I did |
|---|---|---|
| Planning | Suggested the stack, data model, API list and build order | Chose FastAPI and the order of work |
| Setup | explained errors and solutions | Worte most of the code ran everything and fixed my folder and Git mistakes |
| Tests | Wrote some test code | Wrote most test code |
| Code | Wrote some of the routes in `main.py` | Wrote most of the routes in `main.py`, ran, committed and pushed each step, kept red-green commits |
|Frontend | AI gave sugestions and solved errors in the react page | Worte code for the react page, set up Vite and Tailwind, fixed folder and connection errors, and tested booking and cancelling in the browser|

Chat transcripts are in `prompts/`. Every AI-assisted commit has a `Co-authored-by` trailer.