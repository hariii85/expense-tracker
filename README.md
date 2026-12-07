# Personal Expense Tracker

A simple web app that helps a college student record expenses, see where their money goes, and stay within a monthly budget.

![Dashboard](screenshots/04-budget-exceeded.png)

## Features

**Expense management**
- Add, view, edit and delete expenses (delete asks for confirmation)
- Each expense has a title, amount, category, date and optional description
- List is sorted by date, most recent first

**Categories:** Food, Travel, Shopping, Bills, Entertainment, Others

**Summary (for the selected month)**
- Total amount spent and number of expenses
- Total per category, with a bar for each
- Highest spending category (all tied categories are shown if there is a tie)

**Filtering and search**
- Filter by category
- Search by title (case-insensitive)
- Filter by date range
- Filters can be combined and cleared with one click

**Monthly budget**
- Set a budget for any month
- Shows budget, amount spent and amount remaining, with a progress bar
- Warning at 80% usage, and a clear "exceeded by ₹X" warning when over budget

**Extras**
- Duplicate detection: asks before saving an expense identical to an existing one
- Dark mode (follows the system setting)
- Responsive layout for desktop and mobile
- 52 automated tests

## Tech stack and why

| Layer | Choice | Reason |
|-------|--------|--------|
| Backend | **Python 3 + Flask** | Python is my main language. Flask is small and easy to read, so the business logic stays visible instead of being hidden by a framework. |
| Database | **SQLite** | Needs no server or setup, stores data in a single file, and is enough for a single-user app. Data persists across restarts. |
| Frontend | **HTML, CSS, vanilla JavaScript** | No build step or extra dependencies. The reviewer can run the whole project with one command. |
| Tests | **pytest** | Standard Python testing tool; Flask's test client lets me test the API without starting a server. |

## Project structure

```
expense-tracker/
├── backend/
│   ├── __init__.py      # App factory: creates the Flask app, DB and routes
│   ├── db.py            # SQLite connection and table schema
│   ├── repository.py    # Data access: the only file with SQL
│   ├── services.py      # Business logic: duplicates, totals, budget maths
│   ├── validators.py    # Input validation and amount parsing
│   └── routes.py        # REST API endpoints and error responses
├── frontend/
│   ├── index.html
│   ├── styles.css
│   └── app.js           # UI logic; calls the REST API
├── tests/
│   ├── test_validators.py
│   └── test_api.py
├── screenshots/
├── run.py               # Entry point
├── requirements.txt
├── README.md
└── TESTING.md
```

Each layer has one job: **routes** handle HTTP, **services** hold the business rules, **repository** talks to the database, and **validators** check input. The frontend only talks to the backend through the API.

## How to run

Requires **Python 3.10+**.

```bash
# 1. Clone and enter the project
git clone <repo-url>
cd expense-tracker

# 2. Create a virtual environment and install dependencies
python -m venv venv
# Windows:      venv\Scripts\activate
# macOS/Linux:  source venv/bin/activate
pip install -r requirements.txt

# 3. Start the app
python run.py
```

Open **http://127.0.0.1:5000** in your browser.

The database is created automatically at `data/expenses.db`. To use a different file, set the `EXPENSE_DB_PATH` environment variable.

**Port 5000 already in use?** (common on macOS, where AirPlay Receiver uses it) Start on another port:

```bash
# macOS/Linux
PORT=5050 python run.py
# Windows (PowerShell)
$env:PORT=5050; python run.py
```

### Run the tests

```bash
python -m pytest -v
```

Tests use a temporary database, so they never touch your real data.

## API

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/expenses?category=&search=&start_date=&end_date=` | List expenses (newest first), with optional filters |
| POST | `/api/expenses` | Create an expense |
| GET | `/api/expenses/<id>` | Get one expense |
| PUT | `/api/expenses/<id>` | Update an expense |
| DELETE | `/api/expenses/<id>` | Delete an expense |
| GET | `/api/summary?month=YYYY-MM` | Totals, category breakdown, highest category and budget status |
| PUT | `/api/budget/<YYYY-MM>` | Set the budget for a month (`{"amount": "5000"}`) |
| DELETE | `/api/budget/<YYYY-MM>` | Remove the budget for a month |
| GET | `/api/categories` | List of categories |

Example request:

```json
POST /api/expenses
{ "title": "Lunch", "amount": "250", "category": "Food", "expense_date": "2026-12-03" }
```

Every API error, including unknown routes (`404`), wrong HTTP methods (`405`) and request bodies over 64 KB (`413`), returns JSON, never an HTML error page. A validation error is a `400` with a message for each invalid field:

```json
{ "error": "validation_error", "fields": { "amount": "Amount must be greater than zero." } }
```

## How the business rules are handled

| Rule | How it is handled |
|------|-------------------|
| Amount must be greater than zero | Checked in the browser and again on the server. Also enforced by a `CHECK` constraint in the database. |
| Title cannot be empty or only spaces | Title is trimmed before checking; extra spaces inside are collapsed. |
| Invalid dates not accepted | Strict `YYYY-MM-DD` parsing, so dates like 30 February are rejected. Future dates are also rejected. |
| Delete updates the summary | Totals are always calculated from the database, never cached, so they are correct after every change. |
| Edit doesn't create a duplicate | Edit is an `UPDATE` on the same id, never a delete-and-insert. |
| Meaningful empty state | Separate messages for "no expenses yet" and "no expenses match your filters". |
| Budget exceeded | Shows "Over budget by ₹X" and a red warning instead of a confusing negative "remaining" value. |
| Accurate decimals | Amounts are converted to **integer paise** (₹12.50 → 1250) using Python's `Decimal`. All maths is done on integers, so values like 0.1 + 0.2 add up to exactly 0.30. The API returns amounts as strings ("300.50") so no precision is lost in JSON. |

## Assumptions

- The app is for **one user** on their own machine, so there is no login.
- The currency is **Indian Rupees (₹)**, with at most 2 decimal places.
- The **summary and budget are per calendar month**, because the assignment talks about a monthly budget. The month picker at the top switches between months. The expense list and its filters are independent of the month, so the student can search across all their history.
- **Future-dated expenses are not allowed.** An expense is money already spent; planned spending would be a separate feature.
- Each month has **its own budget**. A budget set for December doesn't carry over to January.
- The maximum amount for a single expense is ₹1 crore, as a sanity check against typos.

## Answers to the open-ended questions

**1. What assumptions did you make?**

See the Assumptions section above. The main ones: single user, rupees with 2 decimals, the budget and summary work per calendar month, and expenses cannot be dated in the future.

**2. How would you handle a user entering the same expense twice?**

I treat it as a probable mistake, not an error, because a student really can buy the same ₹20 chai twice in one day. If a new expense has the same title (ignoring case), amount, category and date as an existing one, the server returns `409 Conflict` with the existing expense. The UI then shows it and asks "Save it anyway?". Saving only happens if the user confirms. The submit button is also disabled while a request is in progress, so a double-click can't create two records.

**3. What should happen when the monthly budget is reduced below the amount already spent?**

The new budget should still be accepted. The user is allowed to tighten their budget, and blocking them would be frustrating. The app immediately shows that the budget is exceeded and by how much (e.g. "Over budget by ₹1,000"), instead of showing a negative remaining amount, which is easy to misread.

**4. What would you improve with two more days?**

- User accounts, so several students could use one deployment
- Charts of spending over several months
- Export to CSV
- Recurring expenses (rent, subscriptions)
- Pagination for the expense list once it gets long
- Category budgets (e.g. a separate limit for Food)
- Docker setup and a CI pipeline (GitHub Actions) to run the tests on every push

**5. What was the most challenging part, and how did you resolve it?**

Getting the money calculations exactly right. My first thought was to store amounts as floating-point numbers, but floats can't represent values like 0.1 exactly, so totals can drift (0.1 + 0.2 = 0.30000000000000004). For a budget app, a total that is off by a paisa would make the "remaining budget" wrong. I solved it by converting every amount to integer paise with Python's `Decimal` as soon as it enters the backend, doing all sums on integers, and only formatting back to rupees when sending the response. I added a test that adds 0.10, 0.20 and three amounts of 99.99 to confirm the total is exactly ₹300.27.

A second tricky part was duplicate detection while editing. When the user saves an edit without changing anything, the expense matches itself, so a naive check would wrongly call it a duplicate. I fixed this by excluding the expense's own id from the duplicate search during updates, and added a test for that case.

## Known issues and limitations

- No authentication; anyone who can open the app can see the data. This is fine for a local, single-user app, but would need fixing before deploying it online.
- The expense list isn't paginated. That's fine for a student's monthly data, but would be slow with thousands of records.
- Duplicate detection only catches exact matches (same title, amount, category and date). It won't catch "Lunch" vs "Lunch at canteen".
- Delete and duplicate confirmations use the browser's built-in `confirm()` dialog rather than a custom modal.
- The summary shows one month at a time. If you add an expense dated in another month, the app tells you which month it went to, but the summary doesn't switch automatically.
- "Today" is checked in the browser for instant feedback and again on the server for safety. If the browser and server are in different time zones, an expense dated today could be rejected near midnight. Running both on the same machine (the normal setup) avoids this.
- The backend has automated tests; the frontend was tested by hand and with scripted browser runs, but has no automated test suite of its own.

## Use of AI tools

I used Claude (an AI assistant) to help build this project: generating the initial code structure, the backend layers, the frontend and the test cases, based on the requirements in the assignment.

What I did myself:
- Read through every file to understand how the layers fit together (routes → services → repository → validators)
- Ran the app locally and went through the assignment's ₹5,000 scenario by hand (edit lunch, delete movie, add ₹3,000)
- Tested the edge cases in the browser: zero and negative amounts, blank titles, invalid dates, duplicates, empty states and the mobile layout
- Ran the automated test suite (52 tests passing)
- Reviewed the design decisions, such as storing money as integer paise and treating duplicates as a warning rather than an error, so I can explain them in the follow-up discussion

## Screenshots

| | |
|---|---|
| Dashboard with sample data ![](screenshots/01-dashboard.png) | Validation errors ![](screenshots/02-validation-errors.png) |
| Editing an expense ![](screenshots/03-editing.png) | Budget exceeded ![](screenshots/04-budget-exceeded.png) |
| No search results ![](screenshots/05-no-results.png) | Filter by category ![](screenshots/06-filter-category.png) |
| Mobile view ![](screenshots/07-mobile.png) | |
