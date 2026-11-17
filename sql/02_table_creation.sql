
-- ============================================
-- HabitIQ: Dimension Tables
-- ============================================

-- 1. Habit master dimension
CREATE TABLE habitiq.dim_habit (
    habit_id          text          NOT NULL,
    habit_name        text          NOT NULL,
    category          text          NOT NULL,
    unit              text          NOT NULL,
    daily_target      numeric(10,2) NOT NULL,
    habit_type        text          NOT NULL,
    target_direction  text          NOT NULL,
    start_date        date          NOT NULL,
    end_date          date,
    frequency         text          NOT NULL,
    priority          text          NOT NULL,
    is_active         boolean       NOT NULL DEFAULT true,

    CONSTRAINT pk_dim_habit PRIMARY KEY (habit_id),
    CONSTRAINT uq_dim_habit_name UNIQUE (habit_name),
    CONSTRAINT ck_dim_habit_target CHECK (daily_target > 0),
    CONSTRAINT ck_dim_habit_type
        CHECK (habit_type IN ('Duration', 'Count', 'Measurement')),
    CONSTRAINT ck_dim_habit_direction
        CHECK (target_direction IN ('At Least', 'At Most', 'Exact')),
    CONSTRAINT ck_dim_habit_frequency
        CHECK (frequency IN ('Daily', 'Weekly', 'Custom')),
    CONSTRAINT ck_dim_habit_priority
        CHECK (priority IN ('High', 'Medium', 'Low')),
    CONSTRAINT ck_dim_habit_dates
        CHECK (end_date IS NULL OR end_date >= start_date)
);


-- 2. Date dimension
CREATE TABLE habitiq.dim_date (
    full_date     date     NOT NULL,
    date_key      integer  NOT NULL,
    year_number   smallint NOT NULL,
    month_number  smallint NOT NULL,
    month_name    text     NOT NULL,
    day_name      text     NOT NULL,
    is_weekend    boolean  NOT NULL,
    week_start    date     NOT NULL,

    CONSTRAINT pk_dim_date PRIMARY KEY (full_date),
    CONSTRAINT uq_dim_date_key UNIQUE (date_key),
    CONSTRAINT ck_dim_date_month
        CHECK (month_number BETWEEN 1 AND 12),
    CONSTRAINT ck_dim_date_day_name
        CHECK (day_name IN (
            'Monday', 'Tuesday', 'Wednesday', 'Thursday',
            'Friday', 'Saturday', 'Sunday'
        )),
    CONSTRAINT ck_dim_date_week_start
        CHECK (
            EXTRACT(ISODOW FROM week_start) = 1
            AND full_date - week_start BETWEEN 0 AND 6
        )
);


-- 3. Habit schedule dimension
CREATE TABLE habitiq.dim_habit_schedule (
    habit_id      text    NOT NULL,
    day_name      text    NOT NULL,
    is_scheduled  boolean NOT NULL,

    CONSTRAINT pk_dim_habit_schedule
        PRIMARY KEY (habit_id, day_name),
    CONSTRAINT fk_schedule_habit
        FOREIGN KEY (habit_id)
        REFERENCES habitiq.dim_habit (habit_id),
    CONSTRAINT ck_schedule_day
        CHECK (day_name IN (
            'Monday', 'Tuesday', 'Wednesday', 'Thursday',
            'Friday', 'Saturday', 'Sunday'
        ))
);

SELECT
    tablename,
    tableowner
FROM pg_tables
WHERE schemaname = 'habitiq'
ORDER BY tablename;

SELECT
    contype,
    COUNT(*) AS n
FROM pg_constraint
WHERE connamespace = 'habitiq'::regnamespace
  AND contype IN ('p', 'u', 'f', 'c')
GROUP BY contype
ORDER BY contype;

INSERT INTO habitiq.dim_habit (
    habit_id, habit_name, category, unit,
    daily_target, habit_type, target_direction,
    start_date, frequency, priority
)
VALUES (
    'H01', 'Test Duplicate', 'Wellness', 'Hours',
    8, 'Measurement', 'At Least',
    '2026-11-16', 'Daily', 'High'
);


INSERT INTO habitiq.dim_habit (
    habit_id, habit_name, category, unit,
    daily_target, habit_type, target_direction,
    start_date, frequency, priority
)
VALUES (
    'H98', 'Test Zero Target', 'Wellness', 'Hours',
    0, 'Measurement', 'At Least',
    '2026-11-16', 'Daily', 'High'
);



INSERT INTO habitiq.dim_habit (
    habit_id, habit_name, category, unit,
    daily_target, habit_type, target_direction,
    start_date, frequency, priority
)
VALUES (
    'H97', 'Test Invalid Direction', 'Wellness', 'Hours',
    8, 'Measurement', 'Invalid',
    '2026-11-16', 'Daily', 'High'
);


INSERT INTO habitiq.dim_habit (
    habit_id, habit_name, category, unit,
    daily_target, habit_type, target_direction,
    start_date, end_date, frequency, priority
)
VALUES (
    'H96', 'Test Invalid Dates', 'Wellness', 'Hours',
    8, 'Measurement', 'At Least',
    '2026-11-16', '2026-11-15', 'Daily', 'High'
);


INSERT INTO habitiq.dim_habit (
    habit_id, habit_name, category, unit,
    daily_target, habit_type, target_direction,
    start_date, frequency, priority
)
VALUES (
    'H95', NULL, 'Wellness', 'Hours',
    8, 'Measurement', 'At Least',
    '2026-11-16', 'Daily', 'High'
);

INSERT INTO habitiq.dim_habit_schedule (
    habit_id, day_name, is_scheduled
)
VALUES (
    'H77', 'Wednesday', true
);

INSERT INTO habitiq.dim_date (
    full_date, date_key, year_number, month_number,
    month_name, day_name, is_weekend, week_start
)
VALUES (
    '2026-11-18', 20261118, 2026, 11,
    'November', 'Wednesday', false, '2026-11-18'
);


SELECT
    (SELECT COUNT(*) FROM habitiq.dim_habit) AS habit_count,
    (SELECT COUNT(*) FROM habitiq.dim_habit_schedule) AS schedule_count,
    (SELECT COUNT(*) FROM habitiq.dim_date) AS date_count;

	SELECT *
FROM habitiq.dim_habit;

DELETE FROM habitiq.dim_habit
WHERE habit_id = 'H01'
  AND habit_name = 'Test Duplicate';


  BEGIN;

INSERT INTO habitiq.dim_habit (
    habit_id, habit_name, category, unit,
    daily_target, habit_type, target_direction,
    start_date, frequency, priority
)
VALUES (
    'H99', 'Test Habit', 'Wellness', 'Hours',
    8, 'Measurement', 'At Least',
    '2026-11-16', 'Daily', 'High'
);

ROLLBACK;

SELECT *
FROM habitiq.dim_habit
WHERE habit_id = 'H99';


CREATE TABLE habitiq.fact_habit_log (
    log_id          text          NOT NULL,
    log_date        date          NOT NULL,
    habit_id        text          NOT NULL,
    target_value    numeric(10,2) NOT NULL,
    actual_value    numeric(10,2),
    status          text          NOT NULL,
    completion_pct  numeric(8,6),
    notes           text,
    CONSTRAINT pk_fact_habit_log     PRIMARY KEY (log_id),
    CONSTRAINT uq_fact_habit_log_day UNIQUE (habit_id, log_date),
    CONSTRAINT fk_log_habit          FOREIGN KEY (habit_id) REFERENCES habitiq.dim_habit (habit_id),
    CONSTRAINT fk_log_date           FOREIGN KEY (log_date) REFERENCES habitiq.dim_date (full_date),
    CONSTRAINT ck_log_target         CHECK (target_value > 0),
    CONSTRAINT ck_log_actual         CHECK (actual_value >= 0),
    CONSTRAINT ck_log_status         CHECK (status IN ('Completed', 'Partial', 'Missed', 'Not Logged')),
    CONSTRAINT ck_log_completion     CHECK (completion_pct BETWEEN 0 AND 1)
);

CREATE TABLE habitiq.fact_wellness (
    wellness_date      date          NOT NULL,
    sleep_hours        numeric(4,2),
    wake_up_time       time,
    bed_time           time,
    mood_score         smallint,
    energy_score       smallint,
    stress_score       smallint,
    water_intake_l     numeric(4,2),
    screen_time_hours  numeric(4,2),
    reflection         text,
    CONSTRAINT pk_fact_wellness   PRIMARY KEY (wellness_date),
    CONSTRAINT fk_wellness_date   FOREIGN KEY (wellness_date) REFERENCES habitiq.dim_date (full_date),
    CONSTRAINT ck_wellness_sleep  CHECK (sleep_hours BETWEEN 0 AND 24),
    CONSTRAINT ck_wellness_mood   CHECK (mood_score BETWEEN 1 AND 5),
    CONSTRAINT ck_wellness_energy CHECK (energy_score BETWEEN 1 AND 5),
    CONSTRAINT ck_wellness_stress CHECK (stress_score BETWEEN 1 AND 5),
    CONSTRAINT ck_wellness_water  CHECK (water_intake_l BETWEEN 0 AND 10),
    CONSTRAINT ck_wellness_screen CHECK (screen_time_hours BETWEEN 0 AND 24)
);

CREATE TABLE habitiq.fact_reflection (
    reflection_date  date     NOT NULL,
    overall_rating   smallint,
    biggest_win      text,
    main_challenge   text,
    tomorrow_plan    text,
    CONSTRAINT pk_fact_reflection   PRIMARY KEY (reflection_date),
    CONSTRAINT fk_reflection_date   FOREIGN KEY (reflection_date) REFERENCES habitiq.dim_date (full_date),
    CONSTRAINT ck_reflection_rating CHECK (overall_rating BETWEEN 1 AND 5)
);

CREATE TABLE habitiq.fact_goals (
    goal_id          text     NOT NULL,
    habit_id         text     NOT NULL,
    period           text     NOT NULL,
    goal_start_date  date     NOT NULL,
    goal_end_date    date     NOT NULL,
    target_days      smallint NOT NULL,
    unit             text     NOT NULL,
    goal_status      text     NOT NULL,
    CONSTRAINT pk_fact_goals      PRIMARY KEY (goal_id),
    CONSTRAINT uq_fact_goals_goal UNIQUE (habit_id, period, goal_start_date),
    CONSTRAINT fk_goals_habit     FOREIGN KEY (habit_id) REFERENCES habitiq.dim_habit (habit_id),
    CONSTRAINT ck_goals_period    CHECK (period IN ('Weekly', '30-Day')),
    CONSTRAINT ck_goals_dates     CHECK (goal_end_date >= goal_start_date),
    CONSTRAINT ck_goals_target    CHECK (target_days > 0),
    CONSTRAINT ck_goals_unit      CHECK (unit = 'Days'),
    CONSTRAINT ck_goals_status    CHECK (goal_status IN ('Active', 'Paused', 'Cancelled'))
);