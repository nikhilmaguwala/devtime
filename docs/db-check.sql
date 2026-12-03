-- Read-only DevTime health check. Paste into the Neon SQL Editor and press Run.
-- Returns one table. It changes nothing.
SELECT * FROM (
  SELECT 1 AS n, 'accounts' AS section, count(*)::text AS item, '' AS detail FROM users
  UNION ALL
  SELECT 2, 'api key: ' || name, prefix, 'last used ' || coalesce(last_used_at::text, 'never') FROM api_keys
  UNION ALL
  SELECT 3, 'time from ' || source, count(*)::text || ' heartbeats',
         to_timestamp(min(time))::date || ' to ' || to_timestamp(max(time))::date
  FROM heartbeats GROUP BY source
  UNION ALL
  SELECT 4, 'computer', coalesce(machine, 'unknown'), 'last seen ' || to_timestamp(max(time))::date
  FROM heartbeats GROUP BY machine
  UNION ALL
  SELECT 5, 'AI usage: ' || coalesce(tool, 'unknown'), count(*)::text || ' messages',
         to_timestamp(min(time))::date || ' to ' || to_timestamp(max(time))::date
  FROM ai_usage GROUP BY tool
  UNION ALL
  SELECT 6, 'import: ' || status, imported::text || ' heartbeats, reached ' || coalesce(cursor, '-'),
         coalesce(error, created_at::text)
  FROM import_jobs
  UNION ALL
  SELECT 7, 'database size', pg_size_pretty(pg_database_size(current_database())), ''
) t
ORDER BY n, section, item;
