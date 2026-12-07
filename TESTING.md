# Testing

## Automated tests

The project has **52 automated tests** written with `pytest`:

- `tests/test_validators.py` covers input validation (amount, title, date, category, description).
- `tests/test_api.py` covers the REST API end to end against a temporary SQLite database, including the full ₹5,000 scenario from the assignment.

Run them with:

```bash
python -m pytest -v
```

Last run: **52 passed**.

## Documented test scenarios

"Actual result" comes from running the automated tests and from checking the same flow by hand in the browser.

| # | Scenario | Input / action | Expected result | Actual result | Status |
|---|----------|----------------|-----------------|---------------|--------|
| 1 | Initial summary (assignment data) | Budget ₹5,000; add Lunch ₹250, Bus Pass ₹800, Movie ₹350, Groceries ₹1,200, Internet ₹700 | Total ₹3,300; remaining ₹1,700; Food ₹1,450, Travel ₹800, Entertainment ₹350, Bills ₹700; highest = Food | Total ₹3,300.00, remaining ₹1,700.00, Food is highest at ₹1,450.00 | Pass |
| 2 | Scenario 1: edit an expense | Change Lunch from ₹250 to ₹300 | Total ₹3,350; Food ₹1,500; remaining ₹1,650; still 5 expenses (no duplicate) | Total ₹3,350.00, Food ₹1,500.00, count stays 5, same expense id | Pass |
| 3 | Scenario 2: delete an expense | Delete Movie (after confirming) | Total ₹3,000; 4 expenses; Entertainment ₹0; remaining ₹2,000 | Summary updates immediately to ₹3,000.00 / 4 expenses / ₹2,000.00 remaining | Pass |
| 4 | Scenario 3: exceed budget | Add New phone ₹3,000 (Shopping) | Total ₹6,000; "over budget by ₹1,000" warning; highest = Shopping | Red warning shows "exceeded your budget by ₹1,000.00"; top category Shopping (₹3,000.00) | Pass |
| 5 | Amount must be greater than zero | Amount `0`, `-5`, `abc`, `10.555` | Rejected with a clear message; nothing saved | Field error shown in the form; API returns 400; list stays empty | Pass |
| 6 | Title cannot be blank | Title of only spaces | Rejected with "Title cannot be empty." | Field error shown; API returns 400 | Pass |
| 7 | Invalid / future dates | `2026-02-30`, `2026-13-01`, tomorrow's date | Rejected | API returns 400 with a date-specific message | Pass |
| 8 | Decimal accuracy | ₹0.10 + ₹0.20 + 3 × ₹99.99 | Total exactly ₹300.27 | ₹300.27 (amounts stored as integer paise, so no float rounding errors) | Pass |
| 9 | Empty state | No expenses at all | Friendly message instead of an empty screen; summary shows ₹0.00 | "No expenses yet. Add your first expense using the form." | Pass |
| 10 | No search results | Search for `zzz` | "No expenses match your filters" message | Message shown with a hint to clear filters | Pass |
| 11 | Duplicate expense | Add the same title/amount/category/date twice | Warn the user and ask before saving | API returns 409; UI asks for confirmation; saves only if confirmed | Pass |
| 12 | Budget reduced below spending | Spend ₹4,000, then change budget from ₹5,000 to ₹3,000 | Budget accepted; shows over budget by ₹1,000 | Exceeded = true, over by ₹1,000.00 | Pass |
| 13 | Filters | Filter by category, search "LUNCH", date range | Only matching expenses; search is case-insensitive | Correct results for each and for combined filters | Pass |
| 14 | Persistence | Add data, restart the app | Data is still there | Expenses and budget load after restart | Pass |
| 15 | Mobile layout | Open at 390 px width | Single column, no horizontal scrolling | Layout stacks into one column; no horizontal scroll | Pass |
| 16 | Malformed amounts | `1e2`, `+5`, `1,200`, `0x10` | Rejected; only plain numbers accepted | API returns 400 for each; nothing saved | Pass |
| 17 | Script in title (XSS) | Title `<img src=x onerror=alert(1)>` | Shown as plain text; no script runs | Rendered as text, no image element, no alert | Pass |
| 18 | API errors are JSON | Unknown route, PATCH method, oversized body | JSON error with a message, not an HTML page | 404 / 405 / 413 all return JSON | Pass |

Screenshots of these flows are in the `screenshots/` folder.
