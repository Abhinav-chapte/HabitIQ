-- A. one row of summary numbers
SELECT count(*) AS habits, min(daily_target), max(daily_target), avg(daily_target)
FROM habitiq.dim_habit;
-- 8 | 4.00 | 8000.00 | 1042.75   (the average is meaningless: steps, minutes and hours mixed)

-- B. one row per group
SELECT category, count(*) AS habits
FROM habitiq.dim_habit
GROUP BY category
ORDER BY habits DESC, category;
-- Wellness 3, Fitness 2, then Career 1, Personal Development 1, Productivity 1

-- C. join, then group (weekday comes from the date dimension)
SELECT d.day_name, count(*) AS log_rows
FROM habitiq.fact_habit_log AS f
JOIN habitiq.dim_date AS d ON d.full_date = f.log_date
GROUP BY d.day_name
ORDER BY log_rows DESC, d.day_name;
-- Tuesday 40, Monday 35, Saturday 32, Thursday 32, Wednesday 32, Friday 28, Sunday 28

-- D. filter groups with HAVING
SELECT habit_id, count(*) AS log_rows
FROM habitiq.fact_habit_log
GROUP BY habit_id
HAVING count(*) < 30
ORDER BY habit_id;
-- H02 21, H04 26   (the two habits with rest days)

-- E. goals: how many, and how many days in total, per habit and period
SELECT habit_id, period, count(*) AS goals, sum(target_days) AS total_target_days
FROM habitiq.fact_goals
GROUP BY habit_id, period
ORDER BY habit_id, period;
-- 16 rows. H01: 30-Day 1 goal / 24 days; Weekly 4 goals / 24 days. H02: 30-Day 17; Weekly 16.

-- F. LEFT JOIN done right: condition in ON, and count the right-hand column
SELECT h.habit_id, count(f.log_id) AS completed_rows, count(*) AS wrong_count
FROM habitiq.dim_habit AS h
LEFT JOIN habitiq.fact_habit_log AS f ON f.habit_id = h.habit_id AND f.status = 'Completed'
GROUP BY h.habit_id
ORDER BY h.habit_id;
-- 8 rows: completed_rows 0 everywhere, but wrong_count 1 everywhere

-- F2. the same query with the condition moved into WHERE
SELECT h.habit_id, count(f.log_id)
FROM habitiq.dim_habit AS h
LEFT JOIN habitiq.fact_habit_log AS f ON f.habit_id = h.habit_id
WHERE f.status = 'Completed'
GROUP BY h.habit_id;
-- 0 rows (the habits with no match were thrown away)

-- G. a row existing is not the same as a value existing
SELECT count(*) AS dates, count(w.wellness_date) AS wellness_rows, count(w.sleep_hours) AS sleep_logged
FROM habitiq.dim_date AS d
LEFT JOIN habitiq.fact_wellness AS w ON w.wellness_date = d.full_date;
-- 30 | 30 | 0
    