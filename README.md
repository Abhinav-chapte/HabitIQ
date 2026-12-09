HabitIQ: Personal Habit Tracking and Lifestyle Analytics
Demo-data notice: Every published number, chart, report, and dashboard screenshot is generated from the synthetic habitiq_demo dataset using src/demo_data.py with a fixed random seed (42). Personal habit-tracking data is private and is not included. The synthetic dataset contains deliberately generated patterns for demonstration and analysis; it does not represent the behaviour or results of a real person.

Why I built it
I built HabitIQ to track my daily habits and understand how consistently I follow them. I wanted to identify what I was doing well, recognize the habits I was missing, and use data analysis to understand my progress. My goal was to use these insights to improve my habits day by day.
The problem
Tracking habits sounds simple, but analysing habit performance accurately involves several challenges. HabitIQ addresses four important ones:
1. Not Logged is different from Missed. A habit that was not recorded should not automatically be treated as a failure. HabitIQ separates Not Logged from Missed. Completion rate is calculated using logged occurrences, while logging consistency is measured separately.
2. Rest days should not reduce performance. Habits have individual schedules. Rest days are excluded from scheduled occurrences, and the tracking system records only habits scheduled for a particular date.
3. Habits can have different target directions. Some habits have an At Least target, such as studying for a minimum number of hours. Others have an At Most target, such as keeping screen time within a limit. Status and completion-percentage calculations respect the target direction.
4. Metrics should have consistent definitions. Analytical calculations are defined in PostgreSQL views. Python independently calculates relevant metrics so results can be checked and reconciled across the pipeline.
Objectives
- Track daily habits and lifestyle information using a structured Excel workbook with input validation.
- Automatically validate, clean, transform, and load data through a Python ETL pipeline.
- Store data in a relational PostgreSQL database with constraints and relationships.
- Analyse habit consistency, streaks, weekly and monthly performance, and goal progress.
- Explore relationships between sleep, study, screen time, mood, and other lifestyle measures while recognizing the limitations of observational data.
- Build an interactive Power BI dashboard to communicate findings.
- Generate weekly analytical reports in Markdown and CSV formats.
- Automate recurring pipeline execution and maintain logs, data-quality records, health checks, and failure notifications.
At Most habit classification
For Screen Time, the target is at most 4 hours per day. Values up to 4 hours are Completed; values above 4 and up to 5 hours are Partial; values above 5 hours are Missed. Blank values are Not Logged. The 1-hour Partial Tolerance is configurable through 07_Lists_Settings.
Tech stack
Area	Tools and technologies
Data collection	Excel .xlsx, LibreOffice Calc
Programming	Python 3.13
Data processing	pandas 3.1.0, NumPy 2.5.4
Statistical analysis	SciPy 1.18.1
Visualization	Matplotlib 3.11.2, Seaborn 0.13.2
Excel processing	openpyxl 3.1.5
Database	PostgreSQL 18
Database integration	SQLAlchemy 2.1.6, psycopg 3.3.6
Dashboard	Power BI Desktop
Automation	Windows Task Scheduler, batch scripts
Version control	Git and GitHub


The project was developed and tested on Windows 11. Exact Python dependency versions are listed in requirements.txt.
Architecture
```mermaid
flowchart TD
    A[Excel Workbook] --> B[Python ETL Pipeline]
    B --> C[Validation and Cleaning]
    C --> D[Transformation and KPI Calculation]
    D --> E[Processed CSV Outputs]
    E --> F[(PostgreSQL)]
    B --> G[Run and Data Quality Logs]
    B --> H[Workbook Archive]
    F --> I[SQL Analytical Views]
    I --> J[Power BI Dashboard]
    I --> K[Weekly Markdown and CSV Reports]
    I --> L[Python EDA and Statistical Analysis]
    M[Windows Task Scheduler] --> B
    B --> N[Health Check and Failure Notifications]
```
Data model
The PostgreSQL database contains seven tables across two schemas: habitiq for private personal data and habitiq_demo for the synthetic copy. The schema audit reported 45 named constraints: 7 primary keys, 4 unique constraints, 6 foreign keys, and 28 explicitly named business-rule CHECK constraints. PostgreSQL also reports generated NOT NULL checks separately; these are not included in the 45 named-constraint total.
```mermaid
erDiagram
    dim_habit ||--o{ dim_habit_schedule : is_scheduled_on
    dim_habit ||--o{ fact_habit_log : is_logged_as
    dim_habit ||--o{ fact_goals : has_goals
    dim_date ||--o{ fact_habit_log : on_date
    dim_date ||--o| fact_wellness : one_row_per_date
    dim_date ||--o| fact_reflection : one_row_per_date
```
Design decisions
- Derived and time-relative values are not stored. Whether a row is due depends on the analysis date, so it is computed in views. A log row stores the target that applied when it was logged; the habit's unit and direction are joined from dim_habit.
- The database enforces the blank-is-not-zero rule. A log row is Not Logged exactly when its actual value is NULL (ck_log_status_matches_actual), and a completion percentage exists exactly when an actual value does.
- A habit and date can appear only once in the log (UNIQUE (habit_id, log_date)). Wellness and reflection use the date as their key, allowing at most one record per day.
- Performance is defined in SQL views rather than stored summary tables: vw_habit_performance, vw_daily_performance, vw_weekly_performance, vw_monthly_performance, vw_wellness_summary, and vw_goal_progress, plus helper views.
The workbook
The workbook design uses seven sheets: habit master, daily habit log, daily wellness, goals, habit schedule, daily reflection, and lists and settings. Eight habits are tracked, each with a target and direction (At Least or At Most): Sleep Duration, Workout, Walk Steps, Study, English Practice, Meditation, Evening Review, and Screen Time.
- The initial tracking window is 2026-11-16 to 2026-12-15 (30 days), with 227 scheduled log rows generated from the schedule. Workout rest days are Monday and Friday; Study rest day is Sunday.
- There are 40 goals: 8 thirty-day goals and 32 weekly goals, set at 80% of scheduled days.
- Dropdowns and numeric rules restrict invalid entry. Formulas look up targets and units from the habit master, and duplicate keys are highlighted.
- Sleep and Screen Time are entered once in the wellness sheet and read by the habit log.
The ZIP supplied for this README update did not contain the templates/ directory or the blank workbook template. Add the verified blank template to the repository package before relying on the workbook-copy command in the setup instructions below.

ETL pipeline
Run the pipeline with:
python -m src.main
The pipeline extracts workbook data, validates it, cleans it, validates it again, transforms it, writes 14 processed outputs, loads PostgreSQL, optionally archives the workbook, and records the run.
- Validation: Checks keys, required values, types, allowed lists, numeric ranges, entries on unscheduled days, and independently recomputes statuses, percentages, and lookups calculated by Excel.
- Cleaning: Makes mechanical fixes only (trims spaces, matches letter case to allowed lists, performs explicit type conversion, and drops empty unnamed columns) and records each change. Ambiguous issues, such as an unknown habit or duplicate ID, are reported rather than guessed.
- Loading: Uses one database transaction with upserts (INSERT ... ON CONFLICT DO UPDATE) and bound parameters. A row-count check rolls back the transaction if a table would not mirror its processed file.
- Run outcomes: SUCCESS, BLOCKED (validation errors remain and nothing is loaded), or FAILED (unexpected error). Each run adds a row to logs/etl_run_history.csv.
- Workbook archiving: After a successful database load, the pipeline can create timestamped backups in data/archive/runs. Filenames include an 8-character SHA-256 content hash. A duplicate backup is skipped when the newest archived copy has the same content. The default retention limit is 120 copies; older archives are removed when the limit is exceeded. Archive failures are logged without changing the successful database-load status. Use --no-archive to disable archiving.
- Automation and monitoring: Windows Task Scheduler runs the nightly pipeline and Monday weekly report. Pipeline failures are recorded using a local alert flag. The notification module supports Gmail email alerts and Windows desktop notifications. The health check monitors pipeline freshness and database consistency, while src/housekeeping.py rotates logs and removes eligible old log files. Email delivery itself is not claimed as tested by this project audit.
SQL examples
Completion rate and logging consistency
The completion-rate denominator is logged occurrences, not all scheduled occurrences. Logging consistency is calculated separately.
WITH habit_counts AS (
    SELECT h.habit_id,
           h.habit_name,
           count(*) FILTER (WHERE f.status = 'Completed') AS completed,
           count(*) FILTER (WHERE f.status <> 'Not Logged') AS logged,
           count(*) AS scheduled
    FROM habitiq_demo.dim_habit AS h
    JOIN habitiq_demo.fact_habit_log AS f
      ON f.habit_id = h.habit_id
    GROUP BY h.habit_id, h.habit_name
)
SELECT habit_name,
       completed,
       logged,
       scheduled,
       round(100.0 * completed / NULLIF(logged, 0), 1) AS completion_rate_pct,
       round(100.0 * logged / scheduled, 1) AS logging_consistency_pct
FROM habit_counts
ORDER BY completion_rate_pct DESC NULLS LAST;
Streaks and recovery
The SQL streak implementation uses a gaps-and-islands approach. The difference between the row number over all logged rows and the row number within completed/non-completed groups remains constant inside a run:
row_number() OVER (PARTITION BY habit_id ORDER BY log_date)
- row_number() OVER (
    PARTITION BY habit_id, is_completed
    ORDER BY log_date
  ) AS grp
Python calculates current and longest completion streaks for all eight habits. SQL provides a separate streak calculation through vw_habit_streaks; the two implementations are not claimed to have been reconciled. Recovery after a miss uses LAG(status) OVER (PARTITION BY habit_id ORDER BY log_date). Full queries are in sql/04_data_analysis.sql and sql/05_views.sql.
Statistical analysis (synthetic data)
notebooks/03_Exploratory_Data_Analysis.ipynb covers descriptive statistics, an IQR outlier rule with a decision log (flag and investigate; never delete silently), Pearson and Spearman correlations with 95% confidence intervals, a Welch t-test with a Mann–Whitney backup, effect sizes and power, and recovery-after-a-miss analysis using Wilson intervals and Fisher's exact test. Hypotheses were written down before each test was run.
Question	Result on the synthetic data
Sleep and energy	Pearson r = 0.69, 95% CI 0.43 to 0.84, n = 29 (relationship intentionally built into the generator)
Screen time and study hours	r = -0.45, CI -0.74 to -0.03, n = 21; Spearman p = 0.075, so the result is fragile
Water intake and study hours	r = -0.43, p = 0.039, n = 23; no relationship was built into the generator, so this may be a chance result
28 pairs tested	6 had p < 0.05 (about 1.4 expected by chance); 3 survive a Bonferroni correction
Weekday vs weekend completion	79.9% vs 76.6% average daily completion (22 vs 8 days), difference 3.4 percentage points, 95% CI -7.7 to +14.5, Welch p = 0.53; no evidence of a difference was detected
Recovery after a miss	10 of 17 completed afterwards (58.8%, CI 36.0 to 78.4) vs 103 of 185 (55.7%, CI 48.5 to 62.6); Fisher p = 1.0


A pooled comparison of outcomes after a Partial day (41.3%) with outcomes after a Completed day (65.5%) looks large, but is mostly a composition effect: habits that produce Partial days are weaker habits to begin with. These are exploratory results from a small synthetic dataset, not evidence of causation or claims about a real person.
Dashboard
The six-page Power BI report is built on the star schema. Two additional pages support tooltip and drill-through behaviour. Measures aggregate counts before calculating rates; they do not average rates. A banner driven by the SchemaName parameter displays DEMO when the demo schema is loaded.
Page	What it shows
Overview	Scheduled, completed, partial, missed, completion rate, logging consistency, best streak, daily and weekly trends
Habit Performance	Rate by habit and category, status mix, most and least consistent habits
Habit Insights	Missed occurrences, streaks, month comparison
Lifestyle	Sleep, study, exercise and mood; screen time against study; energy and stress; weekday vs weekend
Goals	Goal achievement, 30-day progress, weekly goal grid, insight cards
Calendar	Daily completion heat map and week-over-week change


The demo dashboard is powerbi/HabitIQ_Dashboard_DEMO.pbix. A PDF export is available at reports/HabitIQ_Dashboard_DEMO.pdf; sample weekly reports are in reports/weekly/habitiq_demo/.
Findings from the synthetic demo data
These results describe the generated demo dataset only; none of this section describes a real person.
- Of 227 scheduled occurrences, 114 were Completed, 77 Partial, 19 Missed, and 17 Not Logged: a completion rate of 54.3% of logged habits, with 92.5% of due habits logged.
- Evening Review had the highest completion rate (88.9%) and Sleep Duration the lowest (20.7%). Sleep Duration had no Missed days: 23 of its 29 logged nights were Partial, because the 8-hour target is above the typical night (7.19 hours). A low rate can point to the target, not necessarily effort.
- Screen Time had the most Missed days (7). Weekly goals were met 6 times out of 32.
- No weekday/weekend difference or recovery effect was detected; the confidence intervals show how little this sample can establish.
From real data
Real-data findings will be added after collecting and analysing several months of personal habit-tracking data. The published dashboard and analysis currently use synthetic demo data.
Testing and verification
The following results were found in the supplied project audit materials and test outputs:
- Workbook audit: 64 of 64 workbook checks passed. The checks covered the seven-sheet order, required tables and headers, whitespace, unique IDs and habit/date pairs, the 227 scheduled log rows, 40 goals, target/unit/direction/status/percentage rules, formulas, and validation rules.
- Data-quality tests: The first deliberately broken dataset produced 9 issue records: 4 duplicate-key, 2 duplicate habit/date, 2 invalid habit-ID, and 1 missing-required-value issue. The second produced 14 issue records across range, type, status, percentage, lookup, category, and schedule checks. The clean workbook produced zero issues. Issue-record counts are not described as counts of planted defects.
- Transaction rollback: A deliberately invalid Goal_Status triggered PostgreSQL's ck_goals_status constraint after an earlier dim_habit update. The transaction rolled back, preserving the original H01 value (Sleep Duration).
- Cross-tool reconciliation: Six SQL performance views were reconciled against their corresponding Python outputs with zero unmatched keys and zero mismatches: vw_habit_performance (8 rows), vw_daily_performance (30), vw_weekly_performance (5), vw_monthly_performance (2), vw_wellness_summary (30), and vw_goal_progress (40). Power BI DAX measures were also validated against corresponding SQL calculations.
- Excel formulas and validation: Formula branches and boundaries for Completed, Partial, Missed, and Not Logged were checked.
- Archive retention: The archive test verified creation, duplicate-content skipping, retention of the configured number of recent archives, and preservation of an unrelated notes.txt file.
The ZIP snapshot also contains two notebooks with saved code-cell outputs: notebooks/01_Data_Exploration.ipynb and notebooks/setup_load_tests.ipynb. Their outputs should be reviewed and cleared where appropriate before publication. A clean-clone verification and current Git-status/history check have not been established by inspecting this ZIP alone.
Limitations
- Short tracking window: The initial workbook covers 30 days. Rates and statistical tests are therefore imprecise.
- Synthetic data is published: Findings about personal habits will require months of real entries; personal records are not part of the public demo.
- Observational and single-person design: Correlations are not causes, days may not be independent, and 28 exploratory tests create false-positive risk.
- Manual daily entry: Habits are not detected automatically. Automation starts after the workbook is saved.
- Local automation: Scheduling uses Windows Task Scheduler on a machine that must be running. Power BI refreshes in Desktop. Cloud refresh would require an appropriate gateway and licensing and is not implemented.
- Time-based wellness checks: A check of sleep duration against bed and wake times, and validation rules for time columns, remain future work because the current dataset does not contain actual bed/wake times.
Future improvements
- Track six months of data and analyse personal trends, keeping personal data private.
- Add per-habit recovery analysis when each habit has enough missed occurrences.
- Add automated tests with pytest and continuous integration.
- Consider a gateway and cloud refresh for the report, and a simple data-entry form instead of a spreadsheet.
- Add predictive modelling only if a meaningful question and enough data justify it.
What I learned
Building HabitIQ helped me understand how different tools work together in a real-world data analytics project. I learned how to organize and validate data using Excel, automate data cleaning and transformation with Python, and use PostgreSQL to store, query, and analyse data. I also improved my understanding of SQL joins, aggregations, window functions, and analytical views. Creating the Power BI dashboard helped me turn raw data into meaningful visualizations and insights. Most importantly, I learned how to build an end-to-end data pipeline, test data quality, and structure a project so that it can be maintained and extended over time.
Calculation ownership
Component	Responsibility
Excel	Data entry, input validation, and per-row target, unit, status, and completion percentage
Python	Data extraction, validation, cleaning, transformation, independent formula recalculation, KPI preparation, and statistical analysis
PostgreSQL	Relational storage, constraints, and centralized weekly, monthly, habit, and goal performance definitions through SQL views
Power BI	Dashboard presentation and DAX measures that aggregate counts before calculating rates


Repository structure
The structure below reflects the main source and demo assets represented in the supplied ZIP. The ZIP did not include .gitignore, the templates/ directory, or the blank workbook template, even though the workbook workflow expects that template. Add/restore those repository items before treating this tree as the complete clone layout.
HabitIQ/
├── .env.example
├── requirements.txt
├── data/                         # Local data; personal data is not published
├── notebooks/
│   ├── 01_Data_Exploration.ipynb
│   ├── 02_Data_Cleaning.ipynb
│   ├── 03_Exploratory_Data_Analysis.ipynb
│   ├── setup_environment_test.ipynb
│   ├── setup_generate_goals.ipynb
│   ├── setup_generate_log_rows.ipynb
│   ├── setup_load_tests.ipynb
│   └── setup_workbook_audit.ipynb
├── powerbi/
│   ├── HabitIQ_Dashboard_DEMO.pbix
│   └── HabitIQ_theme.json
├── reports/
│   ├── HabitIQ_Dashboard_DEMO.pdf
│   ├── charts/
│   ├── screenshots/
│   └── weekly/habitiq_demo/
├── scripts/
│   ├── check_archive_retention.py
│   ├── check_weekly_views.sql
│   ├── health_check.py
│   ├── run_pipeline.bat
│   └── run_weekly_report.bat
├── sql/
│   ├── 01_database_setup.sql
│   ├── 02_table_creation.sql
│   ├── 03_constraints_indexes.sql
│   ├── 04_data_analysis.sql
│   ├── 05_views.sql
│   ├── demo/01_demo_schema.sql
│   ├── practice/
│   └── tests/01_schema_checks.sql
└── src/
    ├── alert.py
    ├── alerts.py
    ├── archive.py
    ├── calculate_kpis.py
    ├── clean.py
    ├── database.py
    ├── demo_data.py
    ├── extract.py
    ├── health_check.py
    ├── housekeeping.py
    ├── load.py
    ├── main.py
    ├── transform.py
    ├── validate.py
    └── weekly_report.py
How to run
These steps describe the intended Windows setup. The ZIP snapshot did not include the blank workbook template, so restore templates/HabitIQ_Data_Collection_TEMPLATE.xlsx before following the workbook-copy step.
1. Clone the repository and set up Python
git clone https://github.com/Abhinav-chapte/HabitIQ.git
cd HabitIQ

py -3.13 -m venv .venv
.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
pip install -r requirements.txt
2. Create the PostgreSQL role and database
Using pgAdmin or a PostgreSQL administrator account, create the application role and database:
CREATE ROLE habitiq_app LOGIN PASSWORD 'your_password';
CREATE DATABASE habit_iq_db OWNER habitiq_app;
Use a strong password of your choice.
3. Configure environment variables
Copy .env.example to .env in the project root and update the values:
DB_HOST=localhost
DB_PORT=5432
DB_NAME=habit_iq_db
DB_USER=habitiq_app
DB_PASSWORD=your_password
The .env file contains local credentials and must remain excluded from Git.
4. Create the database schema and tables
Connect to habit_iq_db as habitiq_app in pgAdmin and execute these SQL files in order:
1. sql/01_database_setup.sql
2. sql/02_table_creation.sql
3. sql/03_constraints_indexes.sql
The role and database are created separately in Step 2. The SQL scripts create the application schema and database objects.
5. Prepare the workbook
After restoring the blank workbook template, run:
New-Item -ItemType Directory -Force data\raw
Copy-Item templates\HabitIQ_Data_Collection_TEMPLATE.xlsx data\raw\HabitIQ_Data_Collection.xlsx
Open the copied workbook in LibreOffice Calc, enter habit and lifestyle data, save it, and close the workbook before running the pipeline.
6. Generate and load synthetic demo data
First, execute sql/demo/01_demo_schema.sql in the habit_iq_db database. Then generate and load the synthetic dataset:
python -m src.demo_data
The demo generator uses a fixed random seed of 42 and an analysis cut-off date of 2026-12-15. After loading the demo data, connect to the database and run the following in the same SQL session:
SET search_path TO habitiq_demo;

CREATE OR REPLACE VIEW vw_as_of AS
SELECT DATE '2026-12-15' AS as_of;
Then execute sql/05_views.sql to create the reusable analytical views in the demo schema.
7. Run the health check and weekly report
python -m src.health_check --schema habitiq_demo
python -m src.weekly_report --schema habitiq_demo
The health check examines pipeline and database health. The weekly report generates Markdown and CSV outputs using the SQL analytical views.
8. Run the pipeline with your own data
After entering and saving your workbook, close it and run:
python -m src.main
The pipeline validates and cleans the workbook, transforms the data, calculates KPIs, writes processed CSV outputs, and loads the data into PostgreSQL.

For real-data analysis, create the analytical views in the habitiq schema. In the same SQL session, set the search path and create the analysis-date view:
SET search_path TO habitiq;

CREATE OR REPLACE VIEW vw_as_of AS
SELECT CURRENT_DATE AS as_of;
Then execute sql/05_views.sql.

Pipeline exit codes
Exit code	Meaning
0	Successful pipeline execution
1	Blocked because validation errors remain after cleaning
2	Unexpected pipeline failure


9. Open the Power BI dashboard
Open powerbi/HabitIQ_Dashboard_DEMO.pbix in Power BI Desktop. Update the parameters to match your PostgreSQL environment:
Parameter	Demo value
ServerName	localhost
DatabaseName	habit_iq_db
SchemaName	habitiq_demo


Refresh the data to load the dashboard. For private personal data, use the habitiq schema after preparing its analytical views. Do not publish personal data or the non-demo PBIX file.
Publication note: The README content has been updated against the supplied ZIP and the available audit outputs. A clean-clone verification, final local Git review, and a fresh notebook-output cleanup check still need to be completed before public release.