-- W1: Compare ROW_NUMBER, RANK and DENSE_RANK

WITH per_day AS (
    SELECT
        log_date,
        COUNT(*) AS completed
    FROM habitiq_demo.fact_habit_log
    WHERE status = 'Completed'
    GROUP BY log_date
)

SELECT
    log_date,
    completed,

    ROW_NUMBER() OVER (
        ORDER BY completed DESC, log_date
    ) AS row_num,

    RANK() OVER (
        ORDER BY completed DESC
    ) AS rnk,

    DENSE_RANK() OVER (
        ORDER BY completed DESC
    ) AS dense_rnk

FROM per_day
ORDER BY completed DESC, log_date
LIMIT 7;


-- W2: Calculate day-over-day changes in sleep

SELECT
    wellness_date,
    sleep_hours,

    LAG(sleep_hours) OVER (
        ORDER BY wellness_date
    ) AS prev_sleep,

    sleep_hours - LAG(sleep_hours) OVER (
        ORDER BY wellness_date
    ) AS sleep_change

FROM habitiq_demo.fact_wellness

ORDER BY wellness_date

LIMIT 5;

WITH per_day AS (
    SELECT
        log_date,
        COUNT(*) FILTER (
            WHERE status = 'Completed'
        ) AS completed
    FROM habitiq_demo.fact_habit_log
    GROUP BY log_date
)
SELECT
    log_date,
    completed,
    SUM(completed) OVER (
        ORDER BY log_date
    ) AS running_completed
FROM per_day
ORDER BY log_date
LIMIT 4;

-- W4: Calculate rolling 7-day average sleep

SELECT
    wellness_date,
    sleep_hours,

    ROUND(
        AVG(sleep_hours) OVER w,
        2
    ) AS avg_7d,

    COUNT(sleep_hours) OVER w AS days_used

FROM habitiq_demo.fact_wellness

WINDOW w AS (
    ORDER BY wellness_date
    ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
)

ORDER BY wellness_date
LIMIT 8;

-- W5: Calculate longest and current completion streaks

WITH logged AS (
    SELECT
        habit_id,
        log_date,
        (status = 'Completed') AS is_completed
    FROM habitiq_demo.fact_habit_log
    WHERE status <> 'Not Logged'
      AND log_date <= DATE '2026-12-15'
),

numbered AS (
    SELECT
        habit_id,
        log_date,
        is_completed,

        ROW_NUMBER() OVER (
            PARTITION BY habit_id
            ORDER BY log_date
        )
        -
        ROW_NUMBER() OVER (
            PARTITION BY habit_id, is_completed
            ORDER BY log_date
        ) AS grp

    FROM logged
),

runs AS (
    SELECT
        habit_id,
        grp,
        COUNT(*) AS run_length,
        MAX(log_date) AS run_end
    FROM numbered
    WHERE is_completed
    GROUP BY habit_id, grp
),

last_logged AS (
    SELECT
        habit_id,
        MAX(log_date) AS last_date
    FROM logged
    GROUP BY habit_id
)

SELECT
    h.habit_id,
    h.habit_name,

    COALESCE(MAX(r.run_length), 0) AS longest_streak,

    COALESCE(
        MAX(r.run_length) FILTER (
            WHERE r.run_end = l.last_date
        ),
        0
    ) AS current_streak

FROM habitiq_demo.dim_habit AS h

LEFT JOIN runs AS r
    ON r.habit_id = h.habit_id

LEFT JOIN last_logged AS l
    ON l.habit_id = h.habit_id

GROUP BY
    h.habit_id,
    h.habit_name

ORDER BY h.habit_id;

-- Exercise 1: Find the first completion date for each habit
WITH ranked_habits AS (
    SELECT
        habit_id,
        log_date,
        ROW_NUMBER() OVER (
            PARTITION BY habit_id
            ORDER BY log_date
        ) AS rn
    FROM habitiq_demo.fact_habit_log
    WHERE status = 'Completed'
)
SELECT
    habit_id,
    log_date AS first_completed_date
FROM ranked_habits
WHERE rn = 1
ORDER BY habit_id;

-- Exercise 2: Find the largest day-over-day increase in screen time
WITH screen_time_changes AS (
    SELECT
        wellness_date,
        screen_time_hours,
        screen_time_hours - LAG(screen_time_hours) OVER (
            ORDER BY wellness_date
        ) AS screen_time_change
    FROM habitiq_demo.fact_wellness
)
SELECT
    wellness_date,
    screen_time_hours,
    screen_time_change
FROM screen_time_changes
WHERE screen_time_change IS NOT NULL
ORDER BY screen_time_change DESC, wellness_date
LIMIT 2;

-- Exercise 3: Running total of missed habits
WITH daily_missed AS (
    SELECT
        log_date,
        COUNT(*) FILTER (
            WHERE status = 'Missed'
        ) AS missed_count
    FROM habitiq_demo.fact_habit_log
    GROUP BY log_date
),
running_missed AS (
    SELECT
        log_date,
        missed_count,
        SUM(missed_count) OVER (
            ORDER BY log_date
        ) AS running_missed
    FROM daily_missed
)
SELECT
    log_date,
    missed_count,
    running_missed
FROM running_missed
ORDER BY log_date DESC
LIMIT 1;


-- Exercise 4: Find the best 7-day rolling completion count
WITH daily_completed AS (
    SELECT
        log_date,
        COUNT(*) FILTER (
            WHERE status = 'Completed'
        ) AS completed_count
    FROM habitiq_demo.fact_habit_log
    GROUP BY log_date
),
rolling_completed AS (
    SELECT
        log_date,
        completed_count,
        SUM(completed_count) OVER (
            ORDER BY log_date
            ROWS BETWEEN 6 PRECEDING AND CURRENT ROW
        ) AS rolling_7d_completed
    FROM daily_completed
)
SELECT
    log_date AS period_end_date,
    completed_count,
    rolling_7d_completed
FROM rolling_completed
ORDER BY rolling_7d_completed DESC, log_date
LIMIT 1;

-- Exercise 5:Why does the W5 SQL query remove Not Logged records before applying ROW_NUMBER()? What would change if we kept them?
-- We remove Not Logged records because they represent missing tracking information, not an actual habit outcome. We don't want missing records to affect the streak calculation.