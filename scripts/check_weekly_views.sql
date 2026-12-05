SELECT table_schema, table_name
FROM information_schema.views
WHERE table_schema IN ('habitiq', 'habitiq_demo')
ORDER BY table_schema, table_name;
