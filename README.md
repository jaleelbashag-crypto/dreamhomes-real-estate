# DreamHomes – Real Estate Platform

A starter full-stack real estate application built with Flask, MySQL, HTML, CSS and JavaScript.

## Features
- Customer registration and login with hashed passwords
- Property listing, search and filters
- Property details
- Property visit booking (login required)
- Wishlist (login required)
- Customer enquiries
- Admin dashboard, add/delete property, update booking status
- Responsive UI

## Requirements
- Python 3.10+
- MySQL Server and MySQL Workbench
- VS Code (recommended)

## Setup (Windows PowerShell)

1. Open MySQL Workbench and execute `database.sql`.
2. Open this project folder in VS Code.
3. Create and activate a virtual environment:

   ```powershell
   py -m venv venv
   .\venv\Scripts\Activate.ps1
   ```

4. Install dependencies:

   ```powershell
   pip install -r requirements.txt
   ```

5. Copy `.env.example` to `.env` and enter your actual MySQL password and a long random Flask secret key. Do not share `.env` or commit it to Git.

6. Create the first administrator account:

   ```powershell
   python create_admin.py
   ```

   Enter the admin name, email and password when prompted.

7. Start the app:

   ```powershell
   python app.py
   ```

8. Open http://127.0.0.1:5000

## Admin account
Use the account created with the `create_admin` command, then open `/admin`.
Do not create an admin by changing a public registration form; public registration always creates customer accounts.

## Notes
- This is a local development starter. Before public deployment, set `FLASK_DEBUG=false`, use a strong secret key, HTTPS, CSRF protection, secure cookie settings, rate limiting, upload validation, and production database credentials.
- Property photos in this starter use image URLs. The `property_images` table is included for a later upload feature.
- Booking dates are checked server-side, but production deployments should also add availability/conflict checks.
