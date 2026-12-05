<p align="center">
  <img src="assets/banner.svg" alt="Smart Life Planner banner" width="100%">
</p>

<h1 align="center">Smart Life Planner</h1>

<p align="center">
  <strong>Pakistan Trip Planner + Monthly Budget Manager</strong><br>
  A menu-driven Python application for planning trips, optimizing costs, and managing monthly expenses.
</p>

<p align="center">
  <img src="https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white" alt="Python 3.10+">
  <img src="https://img.shields.io/badge/Tests-280%20passed-2ea44f?logo=pytest&logoColor=white" alt="280 tests passed">
  <img src="https://img.shields.io/badge/Reports-ReportLab-0B7285" alt="ReportLab">
  <img src="https://img.shields.io/badge/Storage-JSON-orange" alt="JSON storage">
</p>

---

## 1. Project Overview

**Smart Life Planner** is a menu-driven Python 3.10+ application that combines two everyday planning tools:

- **Pakistan Trip Planner:** estimates travel expenses, checks whether a trip fits the available budget, and calculates affordable alternatives.
- **Monthly Budget Manager:** organizes planned spending, records expenses, calculates savings, and identifies overspending.

The application uses Object-Oriented Programming (OOP), input validation, JSON persistence, dynamic calculations, exception handling, ReportLab PDF generation, and automated testing.

### Project overview

<p align="center">
  <img src="assets/overview.svg" alt="Smart Life Planner project overview diagram" width="100%">
</p>

### Main features

| Pakistan Trip Planner | Monthly Budget Manager |
|---|---|
| Enter budget, travellers, departure city, days, and nights | Create monthly budgets |
| Choose Budget, Standard, or Premium travel category | Use Home & Kitchen, Personal Finance, or custom categories |
| Select transportation and accommodation preferences | Set planned amounts for categories |
| Explore destinations across Pakistan | Add, update, and delete expenses |
| Calculate a complete trip cost breakdown | View category-wise actual spending |
| Check affordability and budget shortage | Calculate remaining balance and savings |
| Generate dynamically calculated alternatives | Identify category and overall overspending |
| Modify trips using review, confirm, and cancel | Save and load monthly budgets |
| Generate day-wise itineraries | Generate professional PDF reports |
| Save confirmed trips in JSON | Store expenses with their monthly budget |

### Main application menu

```text
1. Pakistan Trip Planner
2. Monthly Budget Manager
3. View Previous Reports
4. Developer Information
5. Exit
```

---

## 2. Folder Structure

```text
python-smart-life-planner/
│
├── main.py
├── README.md
├── requirements.txt
├── pytest.ini
├── .gitignore
│
├── assets/
│   ├── banner.svg
│   ├── overview.svg
│   ├── trip_flow.svg
│   ├── budget_flow.svg
│   └── uml_diagram.svg
│
├── config/
│   └── developer.json
│
├── models/
│   ├── destination.py
│   ├── trip.py
│   ├── expense.py
│   └── budget.py
│
├── services/
│   ├── trip_planner.py
│   ├── trip_calculator.py
│   ├── feasibility_checker.py
│   ├── trip_optimizer.py
│   ├── budget_manager.py
│   └── report_generator.py
│
├── utils/
│   ├── validators.py
│   ├── calculations.py
│   ├── data_manager.py
│   └── errors.py
│
├── pdf/
│   └── pdf_generator.py
│
├── ui/
│   ├── prompts.py
│   ├── trip_menu.py
│   └── budget_menu.py
│
├── data/
│   ├── destinations.json
│   ├── trips.json
│   ├── budgets.json
│   └── reports.json
│
├── reports/
│   └── .gitkeep
│
├── docs/
│   ├── sample_trip_report.pdf
│   ├── sample_budget_report.pdf
│   ├── sample_trip_report-1.png
│   └── sample_budget_report-1.png
│
└── tests/
    ├── conftest.py
    ├── test_validators.py
    ├── test_trip_calculator.py
    ├── test_feasibility_checker.py
    ├── test_trip_optimizer.py
    ├── test_trip_planner.py
    ├── test_budget_manager.py
    ├── test_data_manager.py
    ├── test_pdf_generator.py
    └── test_smart_life_planner.py
```

---

## 3. Pakistan Trip Planner

### Description

The Pakistan Trip Planner calculates estimated travel expenses using the selected destination, available budget, number of travellers, departure city, trip duration, transportation, and accommodation preferences.

It checks whether the complete trip cost fits the budget. If the trip is unaffordable, the optimizer calculates alternatives using the same cost calculator.

### Program flow

<p align="center">
  <img src="assets/trip_flow.svg" alt="Pakistan Trip Planner flowchart" width="100%">
</p>

### Requirements and validation rules

- Travellers: 1–50.
- Trip duration: 1–30 days.
- Nights: 0 to the number of days.
- Travel categories: Budget, Standard, and Premium.
- Destination costs are loaded from `data/destinations.json`.
- Invalid or empty inputs are rejected with a clear prompt.
- A trip must be confirmed before its PDF report can be generated.
- Unconfirmed modifications cannot overwrite the previously confirmed plan.

### Trip cost calculation

| Expense | Calculation |
|---|---|
| Transportation | Per-person round-trip cost × departure-city factor × travellers |
| Rooms | `ceil(travellers / room_capacity)` |
| Accommodation | Room cost × rooms × nights |
| Food | Per-person daily cost × travellers × days |
| Activities | Per-person daily cost × travellers × days |
| Miscellaneous | Per-person daily cost × travellers × days |
| Emergency allowance | 10% of subtotal, rounded up |
| Total | Subtotal + emergency allowance |
| Per-person cost | Total ÷ travellers |
| Remaining budget | Available budget − total cost |

**Calculation notes**

- Accommodation is based on nights, while food, activities, and miscellaneous costs are based on days.
- A zero-night trip therefore has zero accommodation cost.
- All monetary calculations use whole PKR and ceiling rounding where required.
- Budget, Standard, and Premium categories apply different cost factors and default travel preferences.
- Explicit transportation and accommodation preferences override category defaults.
- Destination prices are estimates for planning, not guaranteed market prices.

### Intelligent trip optimization

When the selected trip exceeds the available budget, `TripOptimizer.analyse()` evaluates possible alternatives.

| Optimization option | Purpose |
|---|---|
| Increase budget | Calculates the exact required budget and additional amount |
| Reduce travellers | Finds the largest group size that fits the budget |
| Reduce duration | Finds the longest shorter trip that fits |
| Change destination | Compares other destinations while keeping other settings |
| Adjust preferences | Tests transportation and accommodation combinations |
| Compare and rank | Scores affordable alternatives out of 100 |

The optimizer re-prices candidates using the same trip calculator. Its ranking considers destination preference, travellers kept, trip duration kept, preferences kept, and remaining budget. Lower cost breaks ties.

If no single adjustment is sufficient, the optimizer can search combinations of destination, duration, and traveller count.

### Trip modification workflow

The trip planner protects a confirmed plan while the user considers changes:

1. `propose_change()` creates a pending copy and shows the proposed changes.
2. `confirm_change()` replaces the current plan and saves the confirmed result.
3. `cancel_change()` discards the pending modification.

Leaving the modification workflow without confirmation does not overwrite the confirmed plan.

### Important classes and methods

| Class / method | Responsibility |
|---|---|
| `Destination` | Stores validated destination and cost information |
| `Trip` | Stores trip details and creates modified copies |
| `TripCostCalculator` | Calculates transportation, accommodation, and other costs |
| `TripFeasibilityChecker` | Classifies a trip as Within, Exactly Within, or Over Budget |
| `TripOptimizer.analyse()` | Finds and ranks possible alternatives |
| `TripPlanner` | Manages current, pending, and confirmed trips |
| `propose_change()` | Creates a pending trip modification |
| `confirm_change()` | Confirms and saves a modification |
| `cancel_change()` | Discards a pending modification |

### Expected results

The trip planner displays trip details, cost breakdown, subtotal, emergency allowance, total estimated cost, per-person cost, remaining budget or shortage, feasibility status, affordable alternatives, and a day-wise itinerary.

---

## 4. Monthly Budget Manager

### Description

The Monthly Budget Manager helps users organize monthly finances by setting planned amounts, recording expenses, and reviewing actual spending.

It supports Home & Kitchen, Personal Finance, and custom budget categories.

### Program flow

<p align="center">
  <img src="assets/budget_flow.svg" alt="Monthly Budget Manager flowchart" width="100%">
</p>

### Requirements and validation rules

- Budget month must use the `YYYY-MM` format.
- Users define the total available budget.
- Default categories are created with zero planned amounts.
- Custom categories can be added.
- Expenses can be added, updated, and deleted.
- Expense IDs are generated automatically when omitted.
- Duplicate expense IDs are rejected.
- Expense dates must belong to the selected budget month.
- Budget records and expenses are stored in JSON.
- Budget confirmation is required before PDF generation.

### Budget calculations

| Metric | Formula |
|---|---|
| Total actual spending | Sum of all expenses |
| Remaining balance | Available budget − actual spending |
| Savings | `max(remaining balance, 0)` |
| Savings percentage | Savings ÷ available budget × 100 |
| Unallocated amount | `max(available budget − planned total, 0)` |
| Over-allocated amount | `max(planned total − available budget, 0)` |
| Category overspending | Actual category spending > planned category amount |
| Overall overspending | Actual spending > available budget |

The remaining balance can be negative when actual spending exceeds the available budget. Savings are never reported as a negative amount.

### Important classes and methods

| Class / method | Responsibility |
|---|---|
| `Expense` | Represents an individual expense |
| `Budget` | Manages one month's categories, expenses, and calculations |
| `MonthlyBudgetManager` | Manages multiple monthly budgets and activity |
| `actual_by_category` | Calculates actual spending using `Counter` |
| `expenses_by_category` | Groups expenses using `defaultdict(list)` |
| Budget management methods | Add, update, delete, save, and load expenses |
| Summary methods | Calculate totals, savings, and overspending |

### Expected results

The budget manager displays the monthly budget summary, planned and actual category amounts, total spending, remaining balance, savings, savings percentage, unallocated amount, over-allocation, and overspending status.

---

## 5. UML Diagram

The UML class diagram presents the main application classes and their responsibilities. It is a simplified documentation view of the project architecture; it does not attempt to show every method or dependency.

<p align="center">
  <img src="assets/uml_diagram.svg" alt="Smart Life Planner UML class diagram" width="100%">
</p>

---

## 6. Concepts and Techniques Used

### Core Python

- Variables and data types.
- Conditional statements and loops.
- Functions and reusable code.
- String formatting and f-strings.
- Lists, dictionaries, sets, and tuples.
- List and dictionary comprehensions.

### Object-Oriented Programming

- Classes and objects.
- Encapsulation and properties.
- Setters and validation.
- Inheritance.
- Custom exception hierarchy.
- Separation of responsibilities.

### Python collections

| Collection | Application |
|---|---|
| `Counter` | Calculates actual spending by category |
| `defaultdict(list)` | Groups expenses by category |
| `deque(maxlen=N)` | Maintains bounded activity history |
| `namedtuple` | Represents cost breakdowns, feasibility results, alternatives, and recommendations |

### File handling and error management

- JSON serialization and deserialization.
- Persistent data storage.
- Exception handling.
- Atomic JSON writes.
- Corrupted JSON recovery.
- Backup creation using `.corrupt` files.

### Technologies and libraries

- Python 3.10+
- ReportLab
- Pytest
- pypdf (used by PDF tests)
- JSON
- Git and GitHub

---

## 7. How to Run

### Prerequisites

- Python 3.10 or higher.
- pip package manager.
- Git (for cloning the repository).

### Step 1: Clone the repository

```bash
git clone https://github.com/YOUR_USERNAME/python-smart-life-planner.git
```

### Step 2: Open the project directory

```bash
cd python-smart-life-planner
```

### Step 3: Create and activate a virtual environment

**Windows:**

```bash
python -m venv .venv
.venv\Scripts\activate
```

**Linux / macOS:**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### Step 4: Install dependencies

```bash
pip install -r requirements.txt
```

### Step 5: Configure developer information

Open `config/developer.json` and replace the template values with your own information:

```json
{
  "developer_name": "Your Name",
  "github_username": "your-github-username",
  "email": "your-email@example.com"
}
```

Do not put passwords, API keys, or other secrets in this file.

### Step 6: Run the application

```bash
python main.py
```

On systems where `python` points to Python 2 or is not configured, use the Python 3 command:

```bash
python3 main.py
```

### Step 7: Run the tests

```bash
pytest
```

For verbose output:

```bash
pytest -v
```

To run one test module:

```bash
pytest tests/test_trip_optimizer.py
```

---

## 8. Sample Execution

### Pakistan Trip Planner – sample trip

The following sample is included in the project's documented terminal output.

**Input summary**

| Setting | Value |
|---|---:|
| Available budget | PKR 150,000 |
| Travellers | 3 |
| Departure city | Sahiwal |
| Destination | Nathiagali |
| Duration | 4 days / 3 nights |
| Travel category | Standard |

**Sample output**

```text
Affordable destinations (cheapest first):
  1. Nathiagali      PKR 119,130  (remaining PKR 30,870)
  2. Murree          PKR 124,575  (remaining PKR 25,425)
  3. Swat            PKR 147,180  (remaining PKR 2,820)

Trip: Sahiwal -> Nathiagali | 3 traveller(s) | 4 day(s), 3 night(s) | Standard
Transportation                          PKR 16,500
Accommodation                           PKR 51,000
Food                                    PKR 22,800
Activities                              PKR 12,000
Miscellaneous                            PKR 6,000
Subtotal                               PKR 108,300
Emergency allowance (10%)               PKR 10,830
TOTAL ESTIMATED COST                   PKR 119,130
Cost per person                         PKR 39,710
Remaining budget                        PKR 30,870
Status: Within Budget
```

### PDF report previews

The project includes sample trip and budget PDF reports. Their preview images are stored in the repository under `docs/`.

| Trip PDF report | Monthly budget PDF report |
|---|---|
| ![Sample trip PDF report](docs/sample_trip_report-1.png) | ![Sample budget PDF report](docs/sample_budget_report-1.png) |

### Monthly Budget Manager

The budget manager supports creating a monthly budget, setting category plans, recording expenses, and reviewing the resulting summary. The exact figures and console prompts depend on the values entered by the user.

---

## 9. Test Cases

The project contains nine Pytest modules. The test suite was run against the uploaded project and completed successfully.

<details>
<summary><strong>Test result: 280 passed</strong></summary>

```text
280 passed in 1.18s
```

</details>

### Test distribution

| Test module | Tests | Coverage |
|---|---:|---|
| `test_validators.py` | 67 | Input limits, invalid values, menu choices, email, developer configuration |
| `test_trip_calculator.py` | 32 | Cost formulas, room calculations, zero nights, rounding, preferences, city factors |
| `test_feasibility_checker.py` | 12 | Exact budget and boundary conditions |
| `test_trip_optimizer.py` | 22 | Calculated alternatives, ranking, and edge cases |
| `test_trip_planner.py` | 40 | Trip changes, confirmation, cancellation, saving, itinerary |
| `test_budget_manager.py` | 33 | Categories, expenses, savings, overspending, persistence |
| `test_data_manager.py` | 33 | Missing, empty, and corrupted JSON; recovery |
| `test_pdf_generator.py` | 31 | Confirmation rules, PDF content, footer, no-overwrite behaviour |
| `test_smart_life_planner.py` | 10 | End-to-end menu interactions |
| **Total** | **280** | **All test modules** |

### Example test scenarios

**Trip Planner**

- Affordable trip.
- Exact-budget trip.
- Budget one PKR below the trip cost.
- Zero-night trip.
- Invalid traveller count or duration.
- Nights greater than days.
- Propose, cancel, and confirm trip modifications.
- Reject PDF generation for an unconfirmed trip.

**Monthly Budget Manager**

- Create a budget with a valid month.
- Reject an invalid month format.
- Add, update, and delete expenses.
- Reject duplicate or nonexistent expense IDs.
- Reject expense dates outside the selected month.
- Calculate savings and overspending.
- Save and reload budget data.

---

## Additional Project Notes

### JSON data storage

The application stores its data in the `data/` directory:

| File | Purpose |
|---|---|
| `destinations.json` | Destination information and estimated costs |
| `trips.json` | Confirmed trip records |
| `budgets.json` | Monthly budgets and expenses |
| `reports.json` | Generated report records |

The data manager handles missing and empty files, warns about corrupted JSON, creates `.corrupt` backups, and uses atomic writes. Expenses are stored within their respective budget records.

### PDF report generation

The application uses ReportLab to generate trip and budget reports. Reports are written to `reports/`, which is created automatically when needed. Filenames include the report type, date, time, and report ID. Existing reports are not overwritten; a numeric suffix is added when necessary.

PDF generation requires confirmation of the relevant trip or budget. Each page includes developer information and a page number.

### Repository and personal data

The `.gitignore` file excludes generated reports and temporary files. The project is intended to keep the shipped JSON data files as empty placeholders for version control. After using the application, do not commit personal trip or financial records.

### Cost disclaimer

Destination and travel costs are estimates for planning purposes. Actual prices may change depending on travel dates, availability, providers, and personal choices.

---

<p align="center">
  <strong>Smart Life Planner</strong><br>
  Plan Smarter. Travel Better. Manage Your Money.
</p>

<p align="center">
  Developed with Python • ReportLab • Pytest
</p>
