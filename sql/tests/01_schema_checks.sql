ALTER TABLE habitiq.fact_habit_log
    ADD CONSTRAINT ck_log_status_matches_actual
    CHECK ((status = 'Not Logged') = (actual_value IS NULL));

ALTER TABLE habitiq.fact_habit_log
    ADD CONSTRAINT ck_log_pct_matches_actual
    CHECK ((completion_pct IS NULL) = (actual_value IS NULL));

