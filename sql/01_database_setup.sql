
-- Run as habitiq_app, connected to habit_iq_db.
-- The role and database were created in pgAdmin:
--   CREATE ROLE habitiq_app LOGIN PASSWORD '...';
--   CREATE DATABASE habit_iq_db OWNER habitiq_app;

CREATE SCHEMA IF NOT EXISTS habitiq;
