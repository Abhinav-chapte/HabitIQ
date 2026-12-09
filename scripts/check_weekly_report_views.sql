SELECT table_schema, table_name
FROM information_schema.views
WHERE table_schema IN ('habitiq', 'habitiq_demo')
  AND table_name IN (
      'vw_as_of',
      'vw_weekly_performance',
      'vw_habit_log_enriched',
      'vw_goal_progress',
      'vw_habit_streaks',
      'vw_wellness_summary'
  )
ORDER BY table_schema, table_name;
