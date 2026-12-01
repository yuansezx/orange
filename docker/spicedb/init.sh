#!/bin/sh
# 首次初始化（空数据目录）时由 postgres 官方 entrypoint 执行，之后不再运行。
# 参数来自容器环境：SPICEDB_DB_USER / SPICEDB_DB_PASSWORD / SPICEDB_DB_NAME。
set -eu

POSTGRES_USER="${POSTGRES_USER:-postgres}"
: "${SPICEDB_DB_USER:?SPICEDB_DB_USER 未设置}"
: "${SPICEDB_DB_PASSWORD:?SPICEDB_DB_PASSWORD 未设置}"
: "${SPICEDB_DB_NAME:?SPICEDB_DB_NAME 未设置}"

# psql 变量：:"x" 按标识符引用、:'x' 按字符串字面量引用，安全处理特殊字符
psql -v ON_ERROR_STOP=1 --username "$POSTGRES_USER" --dbname postgres \
	-v db_user="$SPICEDB_DB_USER" \
	-v db_password="$SPICEDB_DB_PASSWORD" \
	-v db_name="$SPICEDB_DB_NAME" <<'SQL'
CREATE USER :"db_user" WITH PASSWORD :'db_password';
CREATE DATABASE :"db_name" OWNER :"db_user";
SQL
