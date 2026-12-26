# SPE UNILAG Website — Vercel + Railway + Cloudinary

A Flask-powered SPE UNILAG chapter website with an admin CMS. The project is designed around the intended online architecture from the start:

- **Vercel:** hosts the Flask application and static frontend assets.
- **Railway PostgreSQL:** stores users, website settings, articles, events, executives and publications.
- **Cloudinary:** stores uploaded logos, favicons, hero images, portraits, event images and publication PDFs.
- **GitHub:** source control and deployment trigger for Vercel.

## 1. Create the services

1. Create a GitHub repository and push this project.
2. Create a Railway project and add a PostgreSQL database. Copy its **public** connection URL as `DATABASE_URL` (Vercel cannot use Railway private-network hostnames). Ensure the database allows external connections from Vercel.
3. Create a Cloudinary account. From the dashboard, copy the cloud name, API key and API secret.
4. Import the GitHub repository into Vercel. The included `vercel.json` routes requests to the Flask app in `api/index.py`.

## 2. Configure Vercel environment variables

Add these under Vercel → Project → Settings → Environment Variables (Production, Preview and Development as appropriate):

- `SECRET_KEY` — long, random secret (do not reuse the example).
- `DATABASE_URL` — Railway PostgreSQL connection URL.
- `CLOUDINARY_CLOUD_NAME`
- `CLOUDINARY_API_KEY`
- `CLOUDINARY_API_SECRET`
- `FLASK_ENV=production`

Redeploy after adding/changing environment variables. Never commit `.env` or real credentials to GitHub.

## 3. Create the first administrator

Run this once from your computer after setting the Railway **public** `DATABASE_URL` and `SECRET_KEY` in a local `.env` file (copy `.env.example` to `.env`, then replace the values).

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python create_admin.py
```

The script writes the first admin account to the Railway database. Do not run it with the example SQLite URL if you want the account on production.

## 4. Admin dashboard

Sign in at `/login`, then open `/admin`. The admin can manage:

- Website branding: name, tagline, logo, favicon and brand colours.
- Homepage: hero heading, subtitle, hero image, introduction and statistics.
- About page: history, mission and vision.
- Contact details, social links and footer content.
- Articles: create, edit and delete.
- Events: create, edit and delete.
- Executive profiles: create, edit and delete.
- Publications: upload, edit and delete PDF resources.
- Administrator access and personal profile/password.

## 5. Local preview (optional)

The app can still be previewed locally. If `DATABASE_URL` is omitted, it uses local SQLite, but image uploads require Cloudinary credentials. For production, use Railway PostgreSQL and Cloudinary.

```powershell
python app.py
```

## Important production notes

- Vercel's local filesystem is ephemeral. This app sends uploads directly to Cloudinary and saves their secure URLs in PostgreSQL.
- `db.create_all()` initializes missing tables on startup for this first deployment. For later schema changes, introduce Flask-Migrate/Alembic migrations rather than relying on `create_all()` to alter existing tables.
- Set a strong `SECRET_KEY`, enable HTTPS, and keep all credentials server-side.
- CSRF protection is enabled for forms. Admin access is required for CMS routes. Public registration creates member accounts, not administrators.
- Before public launch, add email verification/password reset, login rate limiting, audit logging, content moderation and a formal privacy policy.
- The admin controls all content and the configurable brand/theme fields included in the editor. Structural layout, component behaviour and animation code remain developer-maintained.

## Project structure

```text
api/index.py          Vercel Python entry point
app.py                Flask app, database models and routes
vercel.json           Vercel routing configuration
create_admin.py       One-time administrator bootstrap
requirements.txt      Python dependencies
templates/            Public pages and admin CMS screens
static/               CSS and JavaScript assets
.env.example          Environment variable template
```
