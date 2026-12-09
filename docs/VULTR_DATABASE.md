# PostgreSQL on the Vultr server

TaxSaathi stores its cases, users, documents, and the rest of the desk in **PostgreSQL on the Vultr server's disk**. The application uses SQLAlchemy and psycopg2. `DATABASE_URL` is the only setting the API reads.

PostgreSQL is the database to run here because the existing data is already PostgreSQL. The models, Alembic migrations, and JSON columns stay as they are. SQLite is only the local-development file used when `DATABASE_URL` is unset and `ENV` is `development`.

There is no Neon client in this repository. After the cutover the API never connects to Neon.

## 1. Install PostgreSQL

On the Vultr Ubuntu server:

```bash
sudo apt update
sudo apt install -y postgresql postgresql-contrib
sudo systemctl enable --now postgresql
```

The cluster files live in PostgreSQL's data directory on the server disk (the Vultr SSD, when that is the root volume). Confirm the path and the disk:

```bash
sudo -u postgres psql -c "SHOW data_directory;"
df -h "$(sudo -u postgres psql -Atqc 'SHOW data_directory;')"
```

On Ubuntu this is `/var/lib/postgresql/<version>/main`. Do not put a database URL that points at Neon, and do not run the API as the `postgres` superuser.

Confirm PostgreSQL is listening on localhost only:

```bash
sudo -u postgres psql -c "SHOW listen_addresses;"
sudo ss -lptn | grep 5432 || true
```

`listen_addresses` should be `localhost`. `ss` should show `127.0.0.1:5432` (and possibly `::1:5432`), not `0.0.0.0:5432`.

`/etc/postgresql/*/main/pg_hba.conf` should allow password login from localhost and nothing else. A stock Ubuntu install looks like this:

```text
local   all   postgres                peer
local   all   all                     peer
host    all   all   127.0.0.1/32      scram-sha-256
host    all   all   ::1/128           scram-sha-256
```

If a line allows `0.0.0.0/0` or a public address, delete it and reload:

```bash
sudo systemctl reload postgresql
```

## 2. Create the role and database

Generate a password. `token_urlsafe` output is safe to put in a URL without extra encoding:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Replace `REPLACE_WITH_PASSWORD` below with that value:

```bash
sudo -u postgres psql -v ON_ERROR_STOP=1 <<'SQL'
CREATE USER taxsaathi WITH PASSWORD 'REPLACE_WITH_PASSWORD';
CREATE DATABASE taxsaathi OWNER taxsaathi;
SQL
sudo -u postgres psql -d taxsaathi -v ON_ERROR_STOP=1 -c "ALTER SCHEMA public OWNER TO taxsaathi;"
```

`taxsaathi` owns its database and the `public` schema, so the app can create tables and sequences. It is not a superuser.

Check the login:

```bash
psql "postgresql://taxsaathi:REPLACE_WITH_PASSWORD@127.0.0.1:5432/taxsaathi" -c "SELECT current_user, current_database();"
```

## 3. Environment variables

In `backend/.env` on the server (the file is not committed):

```env
ENV=production
DATABASE_URL=postgresql://taxsaathi:REPLACE_WITH_PASSWORD@127.0.0.1:5432/taxsaathi
```

Use the same `DATABASE_URL` for Alembic, the copy script, and the API.

| Variable | Who reads it | Purpose |
| :--- | :--- | :--- |
| `DATABASE_URL` | API, Alembic, copy script | PostgreSQL on this server. Required when `ENV` is not `development`. |
| `NEON_DATABASE_URL` | Copy script only | Neon connection string. The API ignores it. |
| `SOURCE_DATABASE_URL` | Copy script only | Alias of `NEON_DATABASE_URL`. |

The API uses a SQLAlchemy pool of 5 connections, with 10 more under burst, and checks the connection before use. That is the pool for this one process. Do not point `DATABASE_URL` at a Neon pooler host.

If the password ever contains `@`, `:`, or `/`, URL-encode it. A password from `token_urlsafe` does not need encoding.

When `ENV` is `production` and `DATABASE_URL` is missing, the process exits. If `DATABASE_URL` is set and PostgreSQL is down, the process exits. It does not switch to SQLite.

### API running in Docker

`127.0.0.1` inside a container is the container, not the host. Keep PostgreSQL bound to localhost and run the API container with host networking so that same URL works:

```bash
docker run -d --name taxsaathi-backend --network host --env-file backend/.env taxsaathi-backend
```

Do not open port 5432 on the public interface to make the container reach the database.

## 4. Create the tables

From the `backend` directory, with the virtualenv active and `DATABASE_URL` set:

```bash
cd backend
python -c "import main; print('tables created')"
alembic upgrade head
```

`import main` runs `Base.metadata.create_all`, which creates every table the models define. `alembic upgrade head` applies the additive migrations (they skip columns and tables that already exist) and stamps `alembic_version`. Run both before serving traffic.

## 5. Copy the data out of Neon

Stop the API first, on this server and on any host that still writes to Neon, so the copy is not racing new rows.

Put the Neon connection string from the Neon console into the environment for this shell only. It must be the direct database URL, and it should include `sslmode=require`. If the host ends in `neon.tech` and `sslmode` is missing, the script adds `sslmode=require`.

```bash
cd backend
export NEON_DATABASE_URL='postgresql://USER:PASSWORD@HOST.neon.tech/neondb?sslmode=require'
export DATABASE_URL='postgresql://taxsaathi:REPLACE_WITH_PASSWORD@127.0.0.1:5432/taxsaathi'
python scripts/migrate_neon_to_postgres.py --dry-run
python scripts/migrate_neon_to_postgres.py
```

What the script does:

- Reads every TaxSaathi table on the source and upserts it into the destination by primary key.
- Copies parent rows before child rows, so firm, user, client, and case ids still match.
- Writes `refresh_tokens.replaced_by_id` after the token rows exist.
- Resets integer sequences (the `activities.id` sequence) so the next activity does not reuse a copied id.
- Does **not** copy `alembic_version`. Step 4 already stamped the destination.
- Does **not** delete rows that exist only on the destination.

A second run updates rows whose primary key already exists and inserts rows that are new on Neon. Destination-only rows stay. Each table is one transaction: if a table fails, the tables that finished stay copied, and running the script again continues safely.

`--dry-run` prints counts and writes nothing.

Check the counts against Neon:

```bash
psql "$DATABASE_URL" -c "SELECT 'firms' AS t, count(*) FROM firms
  UNION ALL SELECT 'users', count(*) FROM users
  UNION ALL SELECT 'clients', count(*) FROM clients
  UNION ALL SELECT 'cases', count(*) FROM cases
  UNION ALL SELECT 'documents', count(*) FROM documents
  UNION ALL SELECT 'activities', count(*) FROM activities
  ORDER BY 1;"
```

Compare those numbers with the dry-run source counts.

## 6. Uploaded scans are not in PostgreSQL

Invoice files live on disk under `data/uploads/`. The `documents.file_path` column stores that path. Copy the directory onto this server if the files are still on the old host:

```bash
ssh user@YOUR_VULTR_HOST "mkdir -p /opt/taxsaathi/data/uploads"
rsync -a ./data/uploads/ user@YOUR_VULTR_HOST:/opt/taxsaathi/data/uploads/
```

Use the real repository path. If that path differs from the path stored in `file_path`, update the column after the copy (stop the API first):

```bash
psql "$DATABASE_URL" -v ON_ERROR_STOP=1 -c "
UPDATE documents
SET file_path = replace(file_path, '/old/repo', '/opt/taxsaathi')
WHERE file_path LIKE '/old/repo/%';
"
```

## 7. Switch the API over

1. `backend/.env` has `ENV=production` and the Vultr `DATABASE_URL` from step 3.
2. Remove `NEON_DATABASE_URL` from the environment and from any service file. The API does not read it, but it should not stay on the server.
3. Start the API the way you already run it. From `backend` by hand:

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000
```

4. Check health. `database` must be `postgresql` and `db` must be `true`:

```bash
curl -s http://127.0.0.1:8000/health
```

5. Sign in and open one case you know was on Neon. The engagement, its documents, and the activity row should be there.

6. Take the first backup (next section).

7. When you have used the Vultr database long enough to trust it, delete the project in the Neon console. Until then, leave Neon read-only so nothing new is written there.

## 8. Backups

Dumps go to `/var/backups/taxsaathi` on the same disk. Mode `0700` keeps them readable only by `postgres`.

```bash
sudo mkdir -p /var/backups/taxsaathi
sudo chown postgres:postgres /var/backups/taxsaathi
sudo chmod 700 /var/backups/taxsaathi
sudo tee /etc/cron.daily/taxsaathi-pg-dump >/dev/null <<'EOF'
#!/bin/sh
set -eu
umask 077
runuser -u postgres -- pg_dump -Fc --dbname=taxsaathi \
  --file="/var/backups/taxsaathi/taxsaathi-$(date +%F).dump"
find /var/backups/taxsaathi -name 'taxsaathi-*.dump' -mtime +14 -delete
EOF
sudo chmod 755 /etc/cron.daily/taxsaathi-pg-dump
sudo /etc/cron.daily/taxsaathi-pg-dump
```

Run one restore into a spare database once, so you know the dump is valid:

```bash
sudo -u postgres createdb taxsaathi_restore_test
sudo -u postgres pg_restore --dbname=taxsaathi_restore_test --no-owner \
  /var/backups/taxsaathi/taxsaathi-YYYY-MM-DD.dump
sudo -u postgres dropdb taxsaathi_restore_test
```

To replace the live database from a dump, stop the API first:

```bash
sudo -u postgres pg_restore --dbname=taxsaathi --clean --if-exists --no-owner \
  /var/backups/taxsaathi/taxsaathi-YYYY-MM-DD.dump
```

Copy `/var/backups/taxsaathi` off the server as well if you want a copy that survives a lost disk. The daily job only protects against deleting rows, not against losing the volume.

## 9. Local development

On a laptop, leave `DATABASE_URL` empty and set `ENV=development`. The API uses `data/app.db`. That file is not the Vultr database and is not read by the copy script.
