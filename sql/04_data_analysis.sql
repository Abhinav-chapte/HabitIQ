
-- ============================================================
-- HabitIQ | Step 4.8: Data Analysis
-- Run this file using the habitiq_demo schema.
-- Completion rate = Completed / Logged
-- Logging consistency = Logged / Scheduled
-- Study hours = Study minutes / 60
-- ============================================================


-- Q1: Which habit has the highest completion rate?
-- Completion rate = Completed / Logged.

SELECT
    f.habit_id,
    h.habit_name,
    COUNT(*) FILTER (WHERE f.status = 'Completed') AS completed,
    COUNT(*) FILTER (WHERE f.status <> 'Not Logged') AS logged,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE f.status = 'Completed')
        / NULLIF(COUNT(*) FILTER (WHERE f.status <> 'Not Logged'), 0),
        2
    ) AS completion_rate_pct
FROM habitiq_demo.fact_habit_log AS f
JOIN habitiq_demo.dim_habit AS h
    ON h.habit_id = f.habit_id
GROUP BY f.habit_id, h.habit_name
HAVING COUNT(*) FILTER (WHERE f.status <> 'Not Logged') > 0
ORDER BY completion_rate_pct DESC, f.habit_id
LIMIT 1;


-- Q2: Which habit has the lowest completion rate?
-- Completion rate = Completed / Logged.

SELECT
    f.habit_id,
    h.habit_name,
    COUNT(*) FILTER (WHERE f.status = 'Completed') AS completed,
    COUNT(*) FILTER (WHERE f.status <> 'Not Logged') AS logged,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE f.status = 'Completed')
        / NULLIF(COUNT(*) FILTER (WHERE f.status <> 'Not Logged'), 0),
        2
    ) AS completion_rate_pct
FROM habitiq_demo.fact_habit_log AS f
JOIN habitiq_demo.dim_habit AS h
    ON h.habit_id = f.habit_id
GROUP BY f.habit_id, h.habit_name
HAVING COUNT(*) FILTER (WHERE f.status <> 'Not Logged') > 0
ORDER BY completion_rate_pct ASC, f.habit_id
LIMIT 1;


-- Q3: What are the total Completed, Partial and Missed records?

SELECT
    COUNT(*) FILTER (WHERE status = 'Completed') AS completed,
    COUNT(*) FILTER (WHERE status = 'Partial') AS partial,
    COUNT(*) FILTER (WHERE status = 'Missed') AS missed,
    COUNT(*) FILTER (WHERE status = 'Not Logged') AS not_logged,
    COUNT(*) AS total_scheduled
FROM habitiq_demo.fact_habit_log;


-- Q4: Which weekday has the highest average study hours?
-- H04 stores study duration in minutes, so divide by 60.
-- Study_days shows the number of observations.

SELECT
    d.day_name,
    COUNT(f.actual_value) AS study_days,
    ROUND(AVG(f.actual_value) / 60.0, 2) AS avg_study_hours
FROM habitiq_demo.fact_habit_log AS f
JOIN habitiq_demo.dim_date AS d
    ON d.full_date = f.log_date
WHERE f.habit_id = 'H04'
  AND f.actual_value IS NOT NULL
GROUP BY d.day_name
ORDER BY avg_study_hours DESC;


-- Q5: What is the average sleep duration overall,
-- and separately for weekdays and weekends?

SELECT
    CASE
        WHEN d.is_weekend IS NULL THEN 'Overall'
        WHEN d.is_weekend = TRUE THEN 'Weekend'
        ELSE 'Weekday'
    END AS day_type,
    COUNT(w.sleep_hours) AS days_count,
    ROUND(AVG(w.sleep_hours), 2) AS avg_sleep_hours
FROM habitiq_demo.fact_wellness AS w
JOIN habitiq_demo.dim_date AS d
    ON d.full_date = w.wellness_date
GROUP BY ROLLUP(d.is_weekend)
ORDER BY
    CASE
        WHEN d.is_weekend = FALSE THEN 1
        WHEN d.is_weekend = TRUE THEN 2
        ELSE 3
    END;


-- Q6: What is the average mood score for different workout groups?
-- Rest day means no H02 workout record.
-- Keep the H02 condition in the LEFT JOIN.

SELECT
    CASE
        WHEN ex.habit_id IS NULL THEN 'Rest day'
        WHEN ex.actual_value >= 30 THEN '30+ minutes'
        ELSE 'Under 30 minutes'
    END AS workout_group,
    COUNT(w.mood_score) AS days_count,
    ROUND(AVG(w.mood_score), 2) AS avg_mood_score
FROM habitiq_demo.fact_wellness AS w
LEFT JOIN habitiq_demo.fact_habit_log AS ex
    ON ex.log_date = w.wellness_date
   AND ex.habit_id = 'H02'
GROUP BY
    CASE
        WHEN ex.habit_id IS NULL THEN 'Rest day'
        WHEN ex.actual_value >= 30 THEN '30+ minutes'
        ELSE 'Under 30 minutes'
    END
ORDER BY avg_mood_score DESC;


-- Q7: What are the current and longest completion streaks
-- for each habit?
-- Not Logged rows are excluded; non-completed logged days
-- break a completion streak.

WITH completed_days AS (
    SELECT
        habit_id,
        log_date,
        ROW_NUMBER() OVER (
            PARTITION BY habit_id
            ORDER BY log_date
        ) AS rn
    FROM habitiq_demo.fact_habit_log
    WHERE status = 'Completed'
),
streak_groups AS (
    SELECT
        habit_id,
        log_date,
        log_date - rn::int AS streak_group
    FROM completed_days
),
streak_lengths AS (
    SELECT
        habit_id,
        streak_group,
        COUNT(*) AS streak_length,
        MAX(log_date) AS streak_end
    FROM streak_groups
    GROUP BY habit_id, streak_group
),
streak_summary AS (
    SELECT
        habit_id,
        MAX(streak_length) AS longest_streak,
        COALESCE(
            MAX(streak_length) FILTER (
                WHERE streak_end = DATE '2026-12-15'
            ),
            0
        ) AS current_streak
    FROM streak_lengths
    GROUP BY habit_id
)
SELECT
    h.habit_id,
    h.habit_name,
    COALESCE(s.current_streak, 0) AS current_streak,
    COALESCE(s.longest_streak, 0) AS longest_streak
FROM habitiq_demo.dim_habit AS h
LEFT JOIN streak_summary AS s
    ON s.habit_id = h.habit_id
ORDER BY h.habit_id;


-- Q8: What is the weekly habit performance?
-- Completion rate = Completed / Logged.

SELECT
    d.week_start,
    COUNT(*) AS scheduled,
    COUNT(*) FILTER (
        WHERE f.status <> 'Not Logged'
    ) AS logged,
    COUNT(*) FILTER (
        WHERE f.status = 'Completed'
    ) AS completed,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE f.status = 'Completed')
        / NULLIF(COUNT(*) FILTER (WHERE f.status <> 'Not Logged'), 0),
        1
    ) AS completion_rate_pct
FROM habitiq_demo.fact_habit_log AS f
JOIN habitiq_demo.dim_date AS d
    ON d.full_date = f.log_date
GROUP BY d.week_start
ORDER BY d.week_start;


-- Q9: Which goals have been achieved, are in progress,
-- or have not been achieved?
-- The demo as-of date is 2026-12-15.

SELECT
    g.goal_id,
    g.habit_id,
    g.period,
    g.target_days,
    COUNT(f.log_id) FILTER (
        WHERE f.status = 'Completed'
    ) AS completed_days,
    CASE
        WHEN g.goal_status <> 'Active' THEN 'Inactive'
        WHEN COUNT(f.log_id) FILTER (
            WHERE f.status = 'Completed'
        ) >= g.target_days THEN 'Achieved'
        WHEN g.goal_end_date >= DATE '2026-12-15' THEN 'In progress'
        ELSE 'Not achieved'
    END AS result
FROM habitiq_demo.fact_goals AS g
LEFT JOIN habitiq_demo.fact_habit_log AS f
    ON f.habit_id = g.habit_id
   AND f.log_date BETWEEN g.goal_start_date AND g.goal_end_date
GROUP BY
    g.goal_id,
    g.habit_id,
    g.period,
    g.target_days,
    g.goal_status,
    g.goal_end_date
ORDER BY g.goal_id;


-- Q10: How does November performance compare with December?
-- Both months cover only part of the month in this demo.

SELECT
    DATE_TRUNC('month', log_date)::date AS month_start,
    COUNT(*) FILTER (
        WHERE status <> 'Not Logged'
    ) AS logged,
    COUNT(*) FILTER (
        WHERE status = 'Completed'
    ) AS completed,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE status = 'Completed')
        / NULLIF(COUNT(*) FILTER (WHERE status <> 'Not Logged'), 0),
        1
    ) AS completion_rate_pct,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE status <> 'Not Logged')
        / NULLIF(COUNT(*), 0),
        1
    ) AS logging_consistency_pct
FROM habitiq_demo.fact_habit_log
GROUP BY DATE_TRUNC('month', log_date)
ORDER BY month_start;


-- Q11: Which habits have the most missed scheduled occurrences?

SELECT
    f.habit_id,
    h.habit_name,
    COUNT(*) FILTER (
        WHERE f.status = 'Missed'
    ) AS missed_occurrences
FROM habitiq_demo.fact_habit_log AS f
JOIN habitiq_demo.dim_habit AS h
    ON h.habit_id = f.habit_id
GROUP BY f.habit_id, h.habit_name
ORDER BY missed_occurrences DESC, f.habit_id;


-- Q12: What is the logging consistency for each habit?
-- Logging consistency = Logged / Scheduled.

SELECT
    f.habit_id,
    h.habit_name,
    COUNT(*) AS scheduled,
    COUNT(*) FILTER (
        WHERE f.status <> 'Not Logged'
    ) AS logged,
    COUNT(*) FILTER (
        WHERE f.status = 'Not Logged'
    ) AS not_logged,
    ROUND(
        100.0 * COUNT(*) FILTER (WHERE f.status <> 'Not Logged')
        / NULLIF(COUNT(*), 0),
        2
    ) AS logging_consistency_pct
FROM habitiq_demo.fact_habit_log AS f
JOIN habitiq_demo.dim_habit AS h
    ON h.habit_id = f.habit_id
GROUP BY f.habit_id, h.habit_name
ORDER BY logging_consistency_pct DESC, f.habit_id;


-- Q13: Which day had the highest number of completed habits?
-- If multiple days tie, the earliest date is displayed first.

SELECT
    log_date,
    COUNT(*) FILTER (
        WHERE status = 'Completed'
    ) AS completed_habits
FROM habitiq_demo.fact_habit_log
GROUP BY log_date
ORDER BY completed_habits DESC, log_date ASC
LIMIT 1;


-- Q14: Is screen time associated with study hours?
-- First query: Pearson correlation using paired non-NULL days.

SELECT
    COUNT(*) AS paired_days,
    ROUND(
        CORR(w.screen_time_hours, s.actual_value / 60.0)::numeric,
        3
    ) AS correlation
FROM habitiq_demo.fact_wellness AS w
JOIN habitiq_demo.fact_habit_log AS s
    ON s.log_date = w.wellness_date
   AND s.habit_id = 'H04'
WHERE w.screen_time_hours IS NOT NULL
  AND s.actual_value IS NOT NULL;


-- Q14 continued: Compare average study hours for screen time
-- of 4 hours or less versus more than 4 hours.

SELECT
    CASE
        WHEN w.screen_time_hours <= 4 THEN 'screen <= 4h'
        ELSE 'screen > 4h'
    END AS screen_time_group,
    COUNT(*) AS days,
    ROUND(AVG(s.actual_value) / 60.0, 2) AS avg_study_hours
FROM habitiq_demo.fact_wellness AS w
JOIN habitiq_demo.fact_habit_log AS s
    ON s.log_date = w.wellness_date
   AND s.habit_id = 'H04'
WHERE w.screen_time_hours IS NOT NULL
  AND s.actual_value IS NOT NULL
GROUP BY screen_time_group
ORDER BY screen_time_group;

-- Interpretation:
-- Correlation indicates association, not causation.
-- The demo data has a deliberately constructed relationship.
-- A small sample cannot establish a real-world causal effect.

-- Q15. Recovery: how often is the next logged occurrence Completed, by the previous status?
WITH logged AS (
    SELECT habit_id, log_date, status
    FROM habitiq_demo.vw_habit_log_enriched
    WHERE is_due AND is_logged
),
pairs AS (
    SELECT habit_id, log_date, status,
           lag(status) OVER (PARTITION BY habit_id ORDER BY log_date) AS prev_status
    FROM logged
)
SELECT prev_status,
       count(*)                                     AS n_next,
       count(*) FILTER (WHERE status = 'Completed') AS completed_next,
       round(100.0 * count(*) FILTER (WHERE status = 'Completed') / count(*), 1) AS completed_pct
FROM pairs
WHERE prev_status IS NOT NULL
GROUP BY prev_status
ORDER BY prev_status;