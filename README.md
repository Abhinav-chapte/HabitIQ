# HabitIQ: Personal Habit Tracking and Lifestyle Analytics

> **Demo data notice:** Every number, chart, report, and dashboard screenshot in this repository is generated from a synthetic demo dataset (`habitiq_demo`) using `src/demo_data.py` with a fixed random seed (42). My personal habit-tracking data is private and is not included in this repository. The synthetic dataset contains intentionally generated patterns for demonstration and analysis; it does not represent the behaviour or results of a real person.

## Why I built it

I built HabitIQ to track my daily habits and understand how consistently I follow them. I wanted to identify what I was doing well, recognize the habits I was missing, and use data analysis to understand my progress. My goal was to use these insights to improve my habits day by day.

## The problem

Tracking habits sounds simple, but analysing habit performance accurately involves several challenges. HabitIQ addresses four important ones:

1. **Not Logged is different from Missed.** A habit that was not recorded should not automatically be treated as a failure. HabitIQ separates `Not Logged` from `Missed`. Completion rate is calculated using logged occurrences, while logging consistency is measured separately.

2. **Rest days should not reduce performance.** Habits have individual schedules. Rest days are excluded from scheduled occurrences, and the tracking system records only habits that are scheduled for a particular date.

3. **Habits can have different target directions.** Some habits have an `At Least` target, such as studying for a minimum number of hours. Others have an `At Most` target, such as keeping screen time within a limit. Status and completion percentage calculations respect the target direction.

4. **Metrics should have consistent definitions.** Analytical calculations are defined centrally in PostgreSQL views. Python independently calculates relevant metrics so that results can be checked and reconciled across the pipeline.

## Objectives

- Track daily habits and lifestyle information using a structured Excel workbook with input validation.
- Automatically validate, clean, transform, and load data through a Python ETL pipeline.
- Store the data in a relational PostgreSQL database with constraints and relationships.
- Analyse habit consistency, streaks, weekly and monthly performance, and goal progress.
- Explore relationships between sleep, study, screen time, mood, and other lifestyle measures using statistical analysis, while recognizing the limitations of observational data.
- Build an interactive Power BI dashboard to communicate important findings.
- Generate weekly analytical reports in Markdown and CSV formats.
- Automate recurring pipeline execution and maintain logs, data-quality records, health checks, and failure alerts.

## Tech stack

| Area | Tools and technologies |
|---|---|
| Data collection | Excel `.xlsx`, LibreOffice Calc |
| Programming | Python 3.13 |
| Data processing | pandas 3.1.0, NumPy 2.5.4 |
| Statistical analysis | SciPy 1.18.1 |
| Visualization | Matplotlib 3.11.2, Seaborn 0.13.2 |
| Excel processing | openpyxl 3.1.5 |
| Database | PostgreSQL 18 |
| Database integration | SQLAlchemy 2.1.6, psycopg 3.3.6 |
| Dashboard | Power BI Desktop |
| Automation | Windows Task Scheduler, batch scripts |
| Version control | Git and GitHub |

The project was developed and tested on Windows 11. Exact Python dependency versions are available in `requirements.txt`.

## Architecture

```mermaid
flowchart TD
    A["Excel Workbook"] --> B["Python ETL Pipeline"]
    B --> C["Validation and Cleaning"]
    C --> D["Transformation and KPI Calculation"]
    D --> E["CSV Outputs"]
    E --> F[("PostgreSQL: habit_iq_db")]

    B --> G["Run Logs and Data Quality Logs"]
    B --> H["Workbook Archive"]

    F --> I["SQL Analytical Views"]
    I --> J["Power BI Dashboard"]
    I --> K["Weekly Reports: Markdown and CSV"]
    I --> L["Python EDA and Statistical Analysis"]

    M["Windows Task Scheduler"] --> B
    B --> N["Health Check and Failure Alerts"]
```

### Calculation ownership

| Component | Responsibility |
|---|---|
| Excel | Data entry, input validation, and per-row target, unit, status, and completion percentage |
| Python | Data extraction, validation, cleaning, transformation, independent formula recalculation, and statistical analysis |
| PostgreSQL | Relational storage, constraints, and centralized weekly, monthly, habit, and goal performance definitions through SQL views |
| Power BI | Dashboard presentation and DAX measures that aggregate counts before calculating rates |

## Repository structure

```text
HabitIQ/
│
├── .env.example
├── .gitignore
├── requirements.txt
│
├── data/                         # Local data; personal data is not published
│
├── logs/
│   └── weekly_report_view_check.sql
│
├── notebooks/
│   ├── 01_Data_Exploration.ipynb
│   ├── 02_Data_Cleaning.ipynb
│   ├── 03_Exploratory_Data_Analysis.ipynb
│   ├── setup_environment_test.ipynb
│   ├── setup_generate_goals.ipynb
│   ├── setup_generate_log_rows.ipynb
│   ├── setup_load_tests.ipynb
│   └── setup_workbook_audit.ipynb
│
├── powerbi/
│   ├── HabitIQ_Dashboard_DEMO.pbix
│   └── HabitIQ_theme.json
│
├── reports/
│   ├── HabitIQ_Dashboard_DEMO.pdf
│   ├── charts/
│   └── screenshots/
│
├── scripts/
│   ├── check_archive_retention.py
│   ├── check_weekly_views.sql
│   ├── health_check.py
│   ├── run_pipeline.bat
│   └── run_weekly_report.bat
│
├── sql/
│   ├── 01_database_setup.sql
│   ├── 02_table_creation.sql
│   ├── 03_constraints_indexes.sql
│   ├── 04_data_analysis.sql
│   ├── 05_views.sql
│   ├── demo/
│   │   └── 01_demo_schema.sql
│   ├── practice/
│   │   ├── 01_basics.sql
│   │   ├── 02_aggregates_joins.sql
│   │   ├── 03_case_cte.sql
│   │   └── 04_windows.sql
│   └── tests/
│       └── 01_schema_checks.sql
│
├── src/
│   ├── alert.py
│   ├── alerts.py
│   ├── archive.py
│   ├── calculate_kpis.py
│   ├── clean.py
│   ├── database.py
│   ├── demo_data.py
│   ├── extract.py
│   ├── health_check.py
│   ├── housekeeping.py
│   ├── load.py
│   ├── main.py
│   ├── transform.py
│   ├── validate.py
│   └── weekly_report.py
│
└── templates/
    └── HabitIQ_Data_Collection_TEMPLATE.xlsx
```

## How to run

### 1. Clone the repository and set up Python

```powershell
git clone https://github.com/<your-username>/HabitIQ.git
cd HabitIQ

py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
```

Replace `<your-username>` with your GitHub username.

### 2. Create the PostgreSQL role and database

Using pgAdmin or a PostgreSQL administrator account, create the application role and database:

```sql
CREATE ROLE habitiq_app LOGIN PASSWORD 'your_password';
CREATE DATABASE habit_iq_db OWNER habitiq_app;
```

Use a strong password of your choice.

### 3. Configure environment variables

Copy `.env.example` to `.env` in the project root.

Update the values:

```env
DB_HOST=localhost
DB_PORT=5432
DB_NAME=habit_iq_db
DB_USER=habitiq_app
DB_PASSWORD=your_password
```

The `.env` file contains local credentials and is excluded from Git.

### 4. Create the database schema and tables

Connect to `habit_iq_db` as `habitiq_app` in pgAdmin and execute these SQL files in order:

1. `sql/01_database_setup.sql`
2. `sql/02_table_creation.sql`
3. `sql/03_constraints_indexes.sql`

The role and database are created separately in Step 2. The SQL setup scripts create the application schema and database objects.

### 5. Prepare the workbook

Copy the blank workbook template:

```powershell
New-Item -ItemType Directory -Force data\raw
Copy-Item templates\HabitIQ_Data_Collection_TEMPLATE.xlsx data\raw\HabitIQ_Data_Collection.xlsx
```

Open the copied workbook in LibreOffice Calc, enter your habit and lifestyle data, save it, and close the workbook before running the pipeline.

### 6. Generate and load synthetic demo data

First, create the demo schema by executing:

```text
sql/demo/01_demo_schema.sql
```

Then generate and load the synthetic dataset:

```powershell
python -m src.demo_data
```

The demo generator uses a fixed random seed of `42` and an analysis cut-off date of `2026-12-15`.

After loading the demo data, connect to the database and run the following in the same SQL session:

```sql
SET search_path TO habitiq_demo;

CREATE OR REPLACE VIEW vw_as_of AS
SELECT DATE '2026-12-15' AS as_of;
```

Then execute:

```text
sql/05_views.sql
```

This creates the reusable analytical views in the demo schema.

### 7. Run the health check and weekly report

```powershell
python -m src.health_check --schema habitiq_demo
python -m src.weekly_report --schema habitiq_demo
```

The health check examines pipeline and database health. The weekly report generates Markdown and CSV outputs using the SQL analytical views.

### 8. Run the pipeline with your own data

After entering and saving your workbook, close it and run:

```powershell
python -m src.main
```

The pipeline validates and cleans the workbook, transforms the data, calculates KPIs, writes CSV outputs, and loads the data into PostgreSQL.

For real-data analysis, create the analytical views in the `habitiq` schema. In the same SQL session, set the search path and create the analysis-date view:

```sql
SET search_path TO habitiq;

CREATE OR REPLACE VIEW vw_as_of AS
SELECT CURRENT_DATE AS as_of;
```

Then execute `sql/05_views.sql`.

**Pipeline exit codes:**

| Exit code | Meaning |
|---|---|
| `0` | Successful pipeline execution |
| `1` | Blocked because validation errors remain after cleaning |
| `2` | Unexpected pipeline failure |

### 9. Open the Power BI dashboard

Open:

```text
powerbi/HabitIQ_Dashboard_DEMO.pbix
```

In Power BI Desktop, update the following parameters to match your PostgreSQL environment:

| Parameter | Demo value |
|---|---|
| `ServerName` | `localhost` |
| `DatabaseName` | `habit_iq_db` |
| `SchemaName` | `habitiq_demo` |

Refresh the data to load the dashboard.

For your own private data, use the `habitiq` schema after preparing its analytical views.

---

**Note:** These instructions describe the intended setup workflow. A clean-clone verification will be performed before treating the repository as fully ready for public release.