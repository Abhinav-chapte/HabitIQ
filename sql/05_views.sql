-- ============================================================
-- HabitIQ - SQL Views
-- Purpose: Create reusable analytical views
-- Schema: Selected through search_path
-- ============================================================

-- View 1: Centralized analysis date
CREATE OR REPLACE VIEW vw_as_of AS
SELECT DATE '2026-12-15' AS as_of;

-- Run with search_path set to ONE schema (habitiq_demo or habitiq), and vw_as_of created first.
DROP VIEW IF EXISTS vw_goal_progress;
DROP VIEW IF EXISTS vw_wellness_summary;
DROP VIEW IF EXISTS vw_monthly_performance;
DROP VIEW IF EXISTS vw_weekly_performance;
DROP VIEW IF EXISTS vw_daily_performance;
DROP VIEW IF EXISTS vw_habit_performance;
DROP VIEW IF EXISTS vw_daily_counts;
DROP VIEW IF EXISTS vw_habit_streaks;
DROP VIEW IF EXISTS vw_habit_log_enriched;

CREATE VIEW vw_habit_log_enriched AS
SELECT f.log_id, f.log_date, f.habit_id,
       h.habit_name, h.category, h.priority, h.target_direction,
       f.target_value, f.actual_value, f.status, f.completion_pct, f.notes,
       d.day_name, d.is_weekend, d.week_start,
       date_trunc('month', f.log_date)::date AS month_start,
       (f.log_date <= a.as_of)               AS is_due,
       (f.status <> 'Not Logged')            AS is_logged
FROM fact_habit_log AS f
JOIN dim_habit AS h ON h.habit_id = f.habit_id
JOIN dim_date  AS d ON d.full_date = f.log_date
CROSS JOIN vw_as_of AS a;

CREATE VIEW vw_habit_streaks AS
WITH logged AS (
    SELECT habit_id, log_date, (status = 'Completed') AS is_completed
    FROM vw_habit_log_enriched
    WHERE is_due AND is_logged
),
numbered AS (
    SELECT habit_id, log_date, is_completed,
           row_number() OVER (PARTITION BY habit_id ORDER BY log_date)
         - row_number() OVER (PARTITION BY habit_id, is_completed ORDER BY log_date) AS grp
    FROM logged
),
runs AS (
    SELECT habit_id, grp, count(*) AS run_length, max(log_date) AS run_end
    FROM numbered
    WHERE is_completed
    GROUP BY habit_id, grp
),
last_logged AS (
    SELECT habit_id, max(log_date) AS last_date FROM logged GROUP BY habit_id
)
SELECT h.habit_id,
       COALESCE(max(r.run_length), 0)::int AS longest_streak,
       COALESCE(max(r.run_length) FILTER (WHERE r.run_end = l.last_date), 0)::int AS current_streak
FROM dim_habit AS h
LEFT JOIN runs AS r ON r.habit_id = h.habit_id
LEFT JOIN last_logged AS l ON l.habit_id = h.habit_id
GROUP BY h.habit_id;

CREATE VIEW vw_habit_performance AS
SELECT e.habit_id, e.habit_name, e.category, e.priority,
       count(*)::int                                                         AS scheduled_total,
       count(*) FILTER (WHERE e.is_due)::int                                 AS due,
       count(*) FILTER (WHERE e.is_due AND e.status = 'Completed')::int      AS completed,
       count(*) FILTER (WHERE e.is_due AND e.status = 'Partial')::int        AS partial,
       count(*) FILTER (WHERE e.is_due AND e.status = 'Missed')::int         AS missed,
       count(*) FILTER (WHERE e.is_due AND NOT e.is_logged)::int             AS not_logged_due,
       count(*) FILTER (WHERE e.is_due AND e.is_logged)::int                 AS logged,
       round(count(*) FILTER (WHERE e.is_due AND e.status = 'Completed')::numeric
             / NULLIF(count(*) FILTER (WHERE e.is_due AND e.is_logged), 0), 6) AS completion_rate,
       round(count(*) FILTER (WHERE e.is_due AND e.is_logged)::numeric
             / NULLIF(count(*) FILTER (WHERE e.is_due), 0), 6)               AS logging_consistency,
       s.current_streak, s.longest_streak
FROM vw_habit_log_enriched AS e
JOIN vw_habit_streaks AS s ON s.habit_id = e.habit_id
GROUP BY e.habit_id, e.habit_name, e.category, e.priority, s.current_streak, s.longest_streak;

CREATE VIEW vw_daily_counts AS
SELECT log_date, day_name, is_weekend, is_due, week_start, month_start,
       count(*) FILTER (WHERE status = 'Completed')::int  AS completed,
       count(*) FILTER (WHERE status = 'Partial')::int    AS partial,
       count(*) FILTER (WHERE status = 'Missed')::int     AS missed,
       count(*) FILTER (WHERE status = 'Not Logged')::int AS not_logged,
       count(*)::int                                      AS scheduled,
       count(*) FILTER (WHERE is_due)::int                AS due,
       count(*) FILTER (WHERE is_logged)::int             AS logged,
       COALESCE(sum(completion_pct), 0)                   AS pct_sum,
       count(completion_pct)::int                         AS pct_n
FROM vw_habit_log_enriched
GROUP BY log_date, day_name, is_weekend, is_due, week_start, month_start;

CREATE VIEW vw_daily_performance AS
SELECT log_date, day_name, is_weekend, is_due,
       completed, partial, missed, not_logged, scheduled, logged,
       round(completed::numeric / NULLIF(logged, 0), 6)                AS completion_rate,
       CASE WHEN is_due THEN round(logged::numeric / scheduled, 6) END AS logging_consistency,
       round(pct_sum / NULLIF(pct_n, 0), 6)                            AS avg_completion_pct
FROM vw_daily_counts;

CREATE VIEW vw_weekly_performance AS
SELECT week_start,
       sum(completed)::int AS completed, sum(partial)::int AS partial, sum(missed)::int AS missed,
       sum(not_logged)::int AS not_logged, sum(scheduled)::int AS scheduled,
       sum(due)::int AS due, sum(logged)::int AS logged,
       round(sum(completed)::numeric / NULLIF(sum(logged), 0), 6) AS completion_rate,
       round(sum(logged)::numeric / NULLIF(sum(due), 0), 6)       AS logging_consistency,
       round(sum(pct_sum) / NULLIF(sum(pct_n), 0), 6)             AS avg_completion_pct
FROM vw_daily_counts
GROUP BY week_start;

CREATE VIEW vw_monthly_performance AS
SELECT month_start,
       sum(completed)::int AS completed, sum(partial)::int AS partial, sum(missed)::int AS missed,
       sum(not_logged)::int AS not_logged, sum(scheduled)::int AS scheduled,
       sum(due)::int AS due, sum(logged)::int AS logged,
       round(sum(completed)::numeric / NULLIF(sum(logged), 0), 6) AS completion_rate,
       round(sum(logged)::numeric / NULLIF(sum(due), 0), 6)       AS logging_consistency,
       round(sum(pct_sum) / NULLIF(sum(pct_n), 0), 6)             AS avg_completion_pct
FROM vw_daily_counts
GROUP BY month_start;

CREATE VIEW vw_wellness_summary AS
SELECT w.wellness_date, d.day_name, d.is_weekend,
       w.sleep_hours, w.wake_up_time, w.bed_time,
       w.mood_score, w.energy_score, w.stress_score,
       w.water_intake_l, w.screen_time_hours,
       ex.actual_value                  AS exercise_minutes,   -- H02 Workout, from the log
       round(st.actual_value / 60, 2)   AS study_hours,        -- H04 Study, minutes to hours
       r.overall_rating
FROM fact_wellness AS w
JOIN dim_date AS d ON d.full_date = w.wellness_date
LEFT JOIN fact_habit_log AS ex ON ex.log_date = w.wellness_date AND ex.habit_id = 'H02'
LEFT JOIN fact_habit_log AS st ON st.log_date = w.wellness_date AND st.habit_id = 'H04'
LEFT JOIN fact_reflection AS r ON r.reflection_date = w.wellness_date;

CREATE VIEW vw_goal_progress AS
SELECT g.goal_id, g.habit_id, g.period, g.goal_start_date, g.goal_end_date, g.target_days,
       count(e.log_id) FILTER (WHERE e.status = 'Completed')::int       AS completed_days,
       count(e.log_id)::int                                             AS scheduled_days,
       count(e.log_id) FILTER (WHERE e.is_due AND NOT e.is_logged)::int AS not_logged_due,
       CASE WHEN g.goal_status <> 'Active' THEN 'Inactive'
            WHEN count(e.log_id) FILTER (WHERE e.status = 'Completed') >= g.target_days THEN 'Achieved'
            WHEN g.goal_end_date >= a.as_of THEN 'In progress'
            ELSE 'Not achieved' END                                     AS result
FROM fact_goals AS g
CROSS JOIN vw_as_of AS a
LEFT JOIN vw_habit_log_enriched AS e
       ON e.habit_id = g.habit_id AND e.log_date BETWEEN g.goal_start_date AND g.goal_end_date
GROUP BY g.goal_id, g.habit_id, g.period, g.goal_start_date, g.goal_end_date,
         g.target_days, g.goal_status, a.as_of;