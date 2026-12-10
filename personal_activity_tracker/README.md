# Personal Activity Tracker (MVP)

A private, single-user activity and exploration tracker. No AI/API tokens are used.

## Stack
- HTML/CSS/JavaScript frontend
- Python FastAPI API on Vercel
- Turso (hosted libSQL) persistent database
- Optional Cloudflare R2 for weekly compressed JSON backups
- Excel (.xlsx) and JSON manual exports

## Important hosting note
Vercel's function filesystem is ephemeral. Do not use a local SQLite file as production storage. This app connects to Turso over its remote HTTP interface. Turso is SQLite-compatible (libSQL), not a local `.sqlite` file.

## 1. Create Turso database
1. Create a Turso account and database.
2. Create a database authentication token.
3. Copy the database URL and token.
4. Keep both private.

## 2. Prepare credentials
Use Python 3.11+ locally:
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate
pip install -r requirements.txt
python scripts_generate_password_hash.py
```
Copy the printed bcrypt hash. Generate two independent random secrets (at least 32 characters) for `SESSION_SECRET` and `CRON_SECRET`, for example with:
```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

## 3. Deploy to Vercel
1. Push this project to a private GitHub repository.
2. Import that repository into Vercel.
3. Add these environment variables in Vercel Project Settings > Environment Variables:
   - `TURSO_DATABASE_URL`
   - `TURSO_AUTH_TOKEN`
   - `ADMIN_USERNAME`
   - `ADMIN_PASSWORD_HASH`
   - `SESSION_SECRET`
   - `CRON_SECRET`
4. Deploy. The FastAPI startup hook creates the two data tables and indexes.
5. Open the Vercel deployment URL and sign in.

The Vercel project uses `api/index.py` as the Python function and `public/index.html` as the static UI. `vercel.json` schedules the weekly backup endpoint for Sunday 02:00 UTC. Vercel Cron availability and frequency depend on your plan; verify the current plan limits before relying on it.

## 4. Configure automatic weekly backups (Cloudflare R2)
Automatic backup requires a destination separate from Turso. Without it, scheduled backups will return a configuration error rather than silently pretending to back up data.

1. Create an R2 bucket.
2. Create an R2 API token/key with object-write permission for that bucket.
3. Add the following Vercel environment variables:
   - `R2_ACCOUNT_ID`
   - `R2_ACCESS_KEY_ID`
   - `R2_SECRET_ACCESS_KEY`
   - `R2_BUCKET_NAME`
4. Redeploy.
5. Test `GET /api/backup` with `Authorization: Bearer <CRON_SECRET>` (use a REST client; do not put the secret in browser code).
6. Confirm a `.json.gz` object appears in the bucket.

The backup is a compressed JSON export of both application tables, not a raw SQLite file. It can be restored/imported with a future restore utility; retain your manual JSON exports too. Set an R2 lifecycle rule to expire old backup objects if desired.

## 5. Manual exports
After signing in:
- **Export Excel** downloads a workbook with `Daily Activity` and `Exploration Notes` sheets.
- Reports tab > **Download JSON backup** downloads all records in portable JSON format.

## 6. Local development
Set environment variables from `.env` in your shell (do not commit `.env`), then:
```bash
uvicorn app.main:app --reload
```
Open `http://127.0.0.1:8000`. For local testing, use a test Turso database and set `ENVIRONMENT=development` in your shell so the session cookie works over local HTTP. On Vercel, leave `ENVIRONMENT` unset (production default) so cookies remain Secure.

## Data model
- `daily_activities`: date, title, category, priority, status, planned/actual minutes, details, next action.
- `exploration_notes`: date, topic, category, explored, key learning, next action, tags.

## Security and operational notes
- Use a unique, long password and unique secrets.
- Keep the GitHub repository private.
- Never commit `.env`, Turso tokens, R2 keys, or password hashes.
- HTTPS-only session cookie, HttpOnly, SameSite=Strict, signed session expiry (14 days).
- This MVP is single-user and does not implement account registration or password reset.
- The login credential is configured through Vercel environment variables.
- The basic app has no persistent server-side rate limiter. Protect the deployment with strong credentials and consider adding a managed rate-limit service before exposing it broadly.
- Test backup and restore procedures before storing critical records.
- Check current Vercel, Turso and Cloudflare pricing/quotas; free-tier eligibility and limits can change.

## Known MVP boundaries
- No file attachments in notes.
- No task recurrence or reminders yet.
- No multi-user support.
- No in-app restore/import yet.
- No raw SQLite database file is stored on Vercel.
