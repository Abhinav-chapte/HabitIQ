-- Show habit_name and unit for habits measured in 'Minutes', ordered by name. Expect 5 rows 
-- (English Practice, Evening Review, Meditation, Study, Workout).

SELECT habit_name, unit
FROM habitiq.dim_habit
WHERE unit = 'Minutes'
ORDER BY habit_name;

-- Show habit_name and daily_target for habits with a target from 10 to 100 inclusive, largest target first, ties broken by name.
-- Expect 4 rows: English Practice 30, Workout 30, Evening Review 15, Meditation 15.

select habit_name , daily_target 
from habitiq.dim_habit
where daily_target  between 10 and 100
order by daily_target desc, habit_name asc ;

-- List the distinct categories of habits with priority High or Medium. Expect 4 rows (Productivity is missing).
select distinct(category) from habitiq.dim_habit
where priority in ('High','Medium');

-- Show the first 10 rows of fact_habit_log by date and then habit (log_id, log_date, habit_id).
-- Expect the 10th row to be L0010 | 2026-11-17 | H03.
select log_id, log_date, habit_id
from habitiq.fact_habit_log
order by  log_date ASC, habit_id ASC
LIMIT 10;
-- Show the schedule rows where is_scheduled is false (habit and day), ordered by habit then day. 
-- Expect 3 rows: H02 Friday, H02 Monday, H04 Sunday.
-- Q5: Days when habits are not scheduled
SELECT habit_id, day_name
FROM habitiq.dim_habit_schedule
WHERE is_scheduled = false
ORDER BY habit_id, day_name;
-- Show goal_id, goal_start_date and target_days for Weekly goals of habit H02, in date order. 
-- Expect 4 rows, each with a target of 4, starting 2026-11-16.
-- Q6: Weekly goals for Workout (H02)
SELECT goal_id, goal_start_date, target_days
FROM habitiq.fact_goals
WHERE habit_id = 'H02'
  AND period = 'Weekly'
ORDER BY goal_start_date ASC;
-- From dim_date, show the weekend dates in the week starting 2026-11-16.
-- Expect 2 rows: 2026-11-21 and 2026-11-22. (Dates are written as '2026-11-16'.)
SELECT full_date
FROM habitiq.dim_date
WHERE week_start = '2026-11-16'
  AND is_weekend = true
ORDER BY full_date;
-- Q7: Weekend dates in the week starting 2026-11-16
-- Count the rows in dim_date from 2026-12-01 onwards. Expect 15.
-- Q8: Count dates from 2026-12-01 onwards
SELECT COUNT(*) AS total_dates
FROM habitiq.dim_date
WHERE full_date >= '2026-12-01';
-- List the habits that are still running (no end date), and explain in one sentence why end_date = NULL would return nothing.
-- Expect 8 rows.
-- Q9: Habits with no end date
SELECT habit_id, habit_name, start_date, end_date
FROM habitiq.dim_habit
WHERE end_date IS NULL
ORDER BY habit_id;