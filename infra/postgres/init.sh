#!/bin/sh
set -eu

psql -X --no-password --set=ON_ERROR_STOP=1 <<'SQL'
\getenv airflow_password AIRFLOW_DB_PASSWORD
\getenv lakehouse_password LAKEHOUSE_DB_PASSWORD

SELECT 'CREATE ROLE airflow LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'airflow') \gexec
SELECT 'CREATE ROLE lakehouse LOGIN' WHERE NOT EXISTS (SELECT FROM pg_roles WHERE rolname = 'lakehouse') \gexec
ALTER ROLE airflow PASSWORD :'airflow_password';
ALTER ROLE lakehouse PASSWORD :'lakehouse_password';

SELECT 'CREATE DATABASE airflow OWNER airflow' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'airflow') \gexec
SELECT 'CREATE DATABASE lakehouse OWNER lakehouse' WHERE NOT EXISTS (SELECT FROM pg_database WHERE datname = 'lakehouse') \gexec
REVOKE CONNECT ON DATABASE airflow, lakehouse FROM PUBLIC;
SQL
