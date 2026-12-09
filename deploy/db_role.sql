-- Database role for the API (run as postgres; install.sh does this).
-- Connects over the local socket with peer auth as OS user "kpdweb": no password.
-- Read-only on the data; read/write only on the account tables.

SELECT 'CREATE ROLE kpdweb LOGIN'
WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'kpdweb') \gexec

GRANT CONNECT ON DATABASE kypolitics TO kpdweb;
\c kypolitics
GRANT USAGE ON SCHEMA public TO kpdweb;
-- Everything that exists today ...
GRANT SELECT ON ALL TABLES IN SCHEMA public TO kpdweb;
-- ... and whatever the R loaders grant to shiny_app in future (they all do).
GRANT shiny_app TO kpdweb;
-- Sign-in, Admin page, Change password
GRANT SELECT, INSERT, UPDATE, DELETE ON app_users, user_permissions, user_features TO kpdweb;
GRANT USAGE, SELECT ON SEQUENCE app_users_id_seq, user_permissions_id_seq TO kpdweb;
-- Free-tier lists: tracked bills, starred races (tables from auth_schema.sql)
GRANT SELECT, INSERT, UPDATE, DELETE ON user_tracked_bills, user_starred_races TO kpdweb;
GRANT USAGE, SELECT ON SEQUENCE user_starred_races_id_seq TO kpdweb;
