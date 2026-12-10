# Sharma Fabricators Website - Running Guide

Python (FastAPI) + Jinja pages + SQLite by default (MySQL optional). Needs **Python 3.10+**.

## 1. Run locally (virtual env)

**Linux / macOS**
```
./setup.sh      # creates venv, installs packages, makes .env
./run.sh        # starts the site
```
**Windows**
```
setup.bat
run.bat
```
**Manual steps (any OS)**
```
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env            # Windows: copy .env.example .env
python run.py
```
Open **http://localhost:8000**. The database and starter data are created automatically on first start.

## 2. Logins (CHANGE THESE IMMEDIATELY)
| Role | Username | Password |
|---|---|---|
| Admin | admin | admin123 |
| Employee | staff | staff123 |

Go to http://localhost:8000/login. Admin: Rates, Settings (GST no, address, GST %, discount), Projects, Enquiries, Users, reports on dashboard.
Employee: create quotations and GST bills only, see only their own documents, no rates/users/reports/delete.
Create new users in Admin > Users, then delete the default ones.

## 3. Your photos
- Service cards use the matching named photos in `static/img/` (for example `UPVC.webp`, `Aluminium.webp`, and `Louvers.jpeg`); the Projects gallery uses the matching project photos.
- `static/img/demo.jpg` remains a fallback for projects created without an uploaded image.
- Project photos: Admin > Projects > upload.

## 4. First things to edit
1. Admin > Settings: real GST number, address, GST %.
2. Admin > Rates: your father's final rates (current ones are placeholders).
3. `.env`: set `BUSINESS_PHONE` (currently 9508777145) and a long random `SECRET_KEY`.

## 5. Using MySQL
Create a database, then in `.env`:
```
DATABASE_URL=mysql+pymysql://user:password@127.0.0.1:3306/sharma
```
Restart. Tables are created automatically.

## 6. Docker (server)
```
docker compose up -d --build
```
Site on port 8000 with MySQL. Put Caddy or Nginx in front for HTTPS on your domain. Change the passwords in `docker-compose.yml`.

## 7. Deploy on Render
1. In Render, choose **New > Blueprint** and connect this GitHub repository.
2. Deploy the `sharma-fabricators` web service. Render generates `SECRET_KEY` and unique initial account passwords.
3. Retrieve the generated `ADMIN_PASSWORD` from the service's Environment settings to log in as `admin`; retrieve `EMPLOYEE_PASSWORD` for `staff`. Keep them private and rotate them after first login.

The free/demo service uses SQLite on ephemeral storage; its data can reset after a restart or redeploy. Do not use it for real customer or billing records without configuring durable storage and backups. Production startup refuses to run unless its secret key and initial account passwords are configured.

## 8. Notes
- Bill numbers: `SF/26-27/0001` (financial year, sequential). Quotations: `SFQ/...`.
- Prices are always recalculated on the server from the rate table.
- GST: CGST + SGST split by default; tick "Other state" for IGST. PDF opens from any document page.
- Width/height are entered in feet; rate is per sq ft.

## 9. Folder map
```
app/main.py        backend, database, billing, PDF
app/templates/     all pages
static/            css, images (demo.jpg), uploads
run.py, setup.*, run.*   venv helpers
```
