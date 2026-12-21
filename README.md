# DreamHomes

DreamHomes is a Flask real-estate app with customer and broker accounts, property search, visit requests, wishlists, service requests, and an admin dashboard.

## Requirements

- Python 3.10 or later
- MySQL Server

## Windows setup

1. Create a MySQL database:

   ```sql
   CREATE DATABASE dreamhomes CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
   ```

2. Create and activate a virtual environment:

   ```powershell
   py -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

3. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

4. Copy `.env.example` to `.env` and set your MySQL credentials and a long random `SECRET_KEY`. Keep `.env` private and never commit it.

5. Create the first admin account:

   ```powershell
   python create_admin.py
   ```

6. Start the app:

   ```powershell
   python run.py
   ```

7. Open http://127.0.0.1:5000. Sign in as the admin and add listings or manage accounts from the admin dashboard.

## Tests

Run the application tests with:

```powershell
python -m unittest discover -s tests -v
```

The app creates missing tables on startup. It does not alter existing MySQL tables; back up existing data and migrate old schemas before running against a database created for a different version of DreamHomes.

This starter is intended for local development. Before public deployment, add CSRF protection, secure-cookie and HTTPS settings, rate limiting, and a real email-based password-reset flow. Do not enable Flask debug mode in production.
