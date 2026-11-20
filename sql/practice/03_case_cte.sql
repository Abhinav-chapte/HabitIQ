-- Exercise 1: Compare weekday and weekend completion rates

SELECT
    CASE
        WHEN d.is_weekend = TRUE THEN 'Weekend'
        ELSE 'Weekday'
    END AS day_type,

    COUNT(*) FILTER (
        WHERE f.status <> 'Not Logged'
    ) AS logged_count,

    COUNT(*) FILTER (
        WHERE f.status = 'Completed'
    ) AS completed_count,

    ROUND(
        COUNT(*) FILTER (WHERE f.status = 'Completed') * 100.0
        / NULLIF(
            COUNT(*) FILTER (WHERE f.status <> 'Not Logged'),
            0
        ),
        1
    ) AS completion_rate

FROM habitiq_demo.fact_habit_log AS f

JOIN habitiq_demo.dim_date AS d
    ON f.log_date = d.full_date

GROUP BY d.is_weekend

ORDER BY d.is_weekend;

-- Exercise 2: Completion rate by habit category

SELECT
    h.category,

    COUNT(*) FILTER (
        WHERE f.status <> 'Not Logged'
    ) AS logged_count,

    COUNT(*) FILTER (
        WHERE f.status = 'Completed'
    ) AS completed_count,

    ROUND(
        COUNT(*) FILTER (WHERE f.status = 'Completed') * 100.0
        / NULLIF(
            COUNT(*) FILTER (WHERE f.status <> 'Not Logged'),
            0
        ),
        1
    ) AS completion_rate

FROM habitiq_demo.fact_habit_log AS f

JOIN habitiq_demo.dim_habit AS h
    ON f.habit_id = h.habit_id

GROUP BY h.category

ORDER BY completion_rate DESC;


-- Exercise 3: Count missed records per habit

SELECT
    h.habit_id,
    h.habit_name,
    COUNT(*) AS missed_count

FROM habitiq_demo.fact_habit_log AS f

JOIN habitiq_demo.dim_habit AS h
    ON f.habit_id = h.habit_id

WHERE f.status = 'Missed'

GROUP BY h.habit_id, h.habit_name

HAVING COUNT(*) >= 1

ORDER BY missed_count DESC, h.habit_id;



-- Exercise 4: Habits with logging consistency below 93%

SELECT
    h.habit_id,
    h.habit_name,

    COUNT(*) FILTER (
        WHERE f.status <> 'Not Logged'
    ) AS logged_count,

    COUNT(*) AS scheduled_count,

    ROUND(
        COUNT(*) FILTER (WHERE f.status <> 'Not Logged') * 100.0
        / NULLIF(COUNT(*), 0),
        1
    ) AS logging_consistency

FROM habitiq_demo.fact_habit_log AS f

JOIN habitiq_demo.dim_habit AS h
    ON f.habit_id = h.habit_id

GROUP BY h.habit_id, h.habit_name

HAVING
    COUNT(*) FILTER (WHERE f.status <> 'Not Logged') * 100.0
    / NULLIF(COUNT(*), 0) < 93

ORDER BY logging_consistency;



-- Exercise 5: Find the top 4 dates with the most completed habits

SELECT
    log_date,
    COUNT(*) AS completed_habits

FROM habitiq_demo.fact_habit_log

WHERE status = 'Completed'

GROUP BY log_date

ORDER BY completed_habits DESC, log_date ASC

LIMIT 4;