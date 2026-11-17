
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
