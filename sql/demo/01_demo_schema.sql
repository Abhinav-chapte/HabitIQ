CREATE SCHEMA IF NOT EXISTS habitiq_demo;

CREATE TABLE habitiq_demo.dim_habit          (LIKE habitiq.dim_habit          INCLUDING ALL);
CREATE TABLE habitiq_demo.dim_date           (LIKE habitiq.dim_date           INCLUDING ALL);
CREATE TABLE habitiq_demo.dim_habit_schedule (LIKE habitiq.dim_habit_schedule INCLUDING ALL);
CREATE TABLE habitiq_demo.fact_habit_log     (LIKE habitiq.fact_habit_log     INCLUDING ALL);
CREATE TABLE habitiq_demo.fact_wellness      (LIKE habitiq.fact_wellness      INCLUDING ALL);
CREATE TABLE habitiq_demo.fact_reflection    (LIKE habitiq.fact_reflection    INCLUDING ALL);
CREATE TABLE habitiq_demo.fact_goals         (LIKE habitiq.fact_goals         INCLUDING ALL);

ALTER TABLE habitiq_demo.dim_habit_schedule ADD CONSTRAINT fk_schedule_habit  FOREIGN KEY (habit_id)        REFERENCES habitiq_demo.dim_habit (habit_id);
ALTER TABLE habitiq_demo.fact_habit_log     ADD CONSTRAINT fk_log_habit       FOREIGN KEY (habit_id)        REFERENCES habitiq_demo.dim_habit (habit_id);
ALTER TABLE habitiq_demo.fact_habit_log     ADD CONSTRAINT fk_log_date        FOREIGN KEY (log_date)        REFERENCES habitiq_demo.dim_date (full_date);
ALTER TABLE habitiq_demo.fact_wellness      ADD CONSTRAINT fk_wellness_date   FOREIGN KEY (wellness_date)   REFERENCES habitiq_demo.dim_date (full_date);
ALTER TABLE habitiq_demo.fact_reflection    ADD CONSTRAINT fk_reflection_date FOREIGN KEY (reflection_date) REFERENCES habitiq_demo.dim_date (full_date);
ALTER TABLE habitiq_demo.fact_goals         ADD CONSTRAINT fk_goals_habit     FOREIGN KEY (habit_id)        REFERENCES habitiq_demo.dim_habit (habit_id);