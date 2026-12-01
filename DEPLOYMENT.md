# Practical 9: Deploy a Django Web Application
## Domain: Courier Service and Parcel Tracking ("Hutch and Go")

---

## 1. Project & Domain Overview
* **Application Name**: Hutch and Go Courier & Logistics
* **Domain**: Courier Service, Consignment Booking & Parcel Tracking
* **Technology Stack**: Python 3.11+, Django 6.1+, SQLite3 / PostgreSQL, HTML5, CSS3, JavaScript, Gunicorn WSGI Server.
* **Core Modules Deployed**:
  1. Customer Portal & Dual-Credential Authentication (Username or Email).
  2. Live Parcel Tracking & Milestone Timeline (`Pending` &rarr; `In Transit` &rarr; `Out for Delivery` &rarr; `Delivered`).
  3. Interactive Shipping Cost & Delivery Time Calculator.
  4. Consignment Management (CRUD) with pagination (`/shipments/`).
  5. User Profile Picture Upload with validation and default avatar fallback.
  6. Production Deployment Health Check API (`/health/`) & Status Dashboard (`/deployment/`).

---

## 2. Production Deployment Architecture

```
                       [ Incoming Client HTTP/HTTPS Request ]
                                          │
                                          ▼
                   [ Cloud Edge / Reverse Proxy (e.g. Render / Nginx) ]
                                          │
                 ┌────────────────────────┴────────────────────────┐
                 ▼                                                 ▼
        [ Static / Media Assets ]                       [ Dynamic Python Requests ]
     • /static/ -> staticfiles/                                    │
     • /media/  -> media/profile_pics/                             ▼
                                                       [ Gunicorn WSGI Server ]
                                                     (mysite.wsgi:application)
                                                                   │
                                                                   ▼
                                                       [ Django Application Core ]
                                                                   │
                                                                   ▼
                                                       [ SQLite3 Database Storage ]
```

### Key Differences: Development vs. Production
| Feature | Development Mode (`DEBUG = True`) | Production Mode (`DEBUG = False`) |
| :--- | :--- | :--- |
| **Server** | Built-in `manage.py runserver` (single-threaded, dev only) | **Gunicorn** WSGI HTTP server (multi-worker, production-grade) |
| **Static Files** | Served dynamically from app directories | Compiled via `collectstatic` into unified `STATIC_ROOT = 'staticfiles/'` |
| **Error Pages** | Detailed traceback with source code | Safe generic HTTP 500/404 error pages |
| **Host Header** | Accepts only local addresses | Strictly checks `ALLOWED_HOSTS` to prevent HTTP Host Header attacks |
| **Security Headers** | Off | `X-Content-Type-Options`, `X-Frame-Options`, `X-XSS-Protection` active |

---

## 3. Production Configuration in `mysite/settings.py`

1. **Environment-Driven Debug & Secret Key**:
   ```python
   SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', 'django-insecure-...')
   DEBUG = os.environ.get('DJANGO_DEBUG', 'True').lower() in ('true', '1')
   ```
2. **Allowed Hosts**:
   ```python
   ALLOWED_HOSTS = [
       '127.0.0.1',
       'localhost',
       'testserver',
       '.onrender.com',
       '.pythonanywhere.com',
       '.railway.app',
       '*',
   ]
   ```
3. **Static & Media Files Configuration**:
   ```python
   STATIC_URL = '/static/'
   STATICFILES_DIRS = [BASE_DIR / 'HutchAndGo' / 'static']
   STATIC_ROOT = BASE_DIR / 'staticfiles'

   MEDIA_URL = '/media/'
   MEDIA_ROOT = BASE_DIR / 'media'
   ```
4. **Production Fallback in `mysite/urls.py`**:
   Ensures static assets and uploaded media files are served even when `DEBUG = False`.

---

## 4. Deployment Artifacts Included in the Project

* **`Procfile`**: Declares the web process command for cloud PaaS (Render, Railway, Heroku):
  ```
  web: gunicorn mysite.wsgi:application --log-file -
  ```
* **`requirements.txt`**: Complete list of pinned dependencies required to run the application:
  ```
  Django>=5.0,<7.0
  pillow>=10.0.0
  gunicorn>=21.0.0
  asgiref>=3.7.0
  sqlparse>=0.5.0
  ```
* **`runtime.txt`**: Specifies the Python engine version (`python-3.11.0`).
* **`build.sh`**: Automated shell script executed by cloud hosts during deployment to install packages, compile static files, and run database migrations.
* **`render.yaml`**: Infrastructure-as-code blueprint for one-click deployment on Render.

---

## 5. Step-by-Step Free Cloud Deployment Guides

### Option A: Free Deployment on Render.com (Recommended)
1. Push your repository to GitHub.
2. Sign in to [Render.com](https://render.com) with GitHub.
3. Click **New +** &rarr; **Web Service** &rarr; Select your GitHub repository.
4. Fill in the following settings:
   * **Name**: `hutch-and-go`
   * **Environment**: `Python`
   * **Build Command**: `./build.sh`
   * **Start Command**: `gunicorn mysite.wsgi:application`
5. Under **Environment Variables**, add:
   * `PYTHON_VERSION` = `3.11.0`
   * `DJANGO_DEBUG` = `False`
   * `DJANGO_SECRET_KEY` = `(generate random string or leave blank for default)`
6. Click **Create Web Service**. Render builds the app, runs `collectstatic`, runs migrations, and assigns a live public URL (e.g. `https://hutch-and-go.onrender.com`).

---

### Option B: Free Deployment on PythonAnywhere.com
1. Create a free account on [PythonAnywhere](https://www.pythonanywhere.com).
2. Go to the **Web** tab &rarr; **Add a new web app** &rarr; **Manual configuration (Python 3.11)**.
3. Open a Bash console and clone or upload your code to `/home/<username>/django_project`.
4. In the console, create a virtualenv and install dependencies:
   ```bash
   mkvirtualenv --python=/usr/bin/python3.11 myenv
   pip install -r requirements.txt
   python manage.py collectstatic --no-input
   python manage.py migrate
   ```
5. On the **Web** tab:
   * Set **Virtualenv path**: `/home/<username>/.virtualenvs/myenv`
   * In **WSGI configuration file**, point `application` to your `mysite.wsgi`:
     ```python
     import os, sys
     path = '/home/<username>/django_project'
     if path not in sys.path:
         sys.path.append(path)
     os.environ['DJANGO_SETTINGS_MODULE'] = 'mysite.settings'
     from django.core.wsgi import get_wsgi_application
     application = get_wsgi_application()
     ```
   * In **Static Files**:
     * URL: `/static/` &rarr; Directory: `/home/<username>/django_project/staticfiles`
     * URL: `/media/` &rarr; Directory: `/home/<username>/django_project/media`
6. Click **Reload <username>.pythonanywhere.com**. Your app is live!

---

## 6. Live Monitoring & Health Endpoints

Once running, the application includes two built-in operational endpoints:

1. **Deployment Status Dashboard**:
   * **URL**: `http://127.0.0.1:8000/deployment/`
   * Displays an interactive visual dashboard showing Database connectivity, WSGI server details, compiled static assets, media storage, parcel metrics, and environment flags.
2. **REST Health Check API**:
   * **URL**: `http://127.0.0.1:8000/health/`
   * Returns JSON payload used by automated uptime monitors:
     ```json
     {
       "status": "healthy",
       "service": "Hutch and Go Courier & Parcel Tracking",
       "domain": "Courier Service and Logistics",
       "environment": "Development",
       "database": "Connected",
       "tracked_shipments_count": 10,
       "media_storage": "Active"
     }
     ```

---

## 7. Viva Questions & Answers for Practical 9

**Q1: What is WSGI and what is Gunicorn?**
> **Answer**: WSGI stands for Web Server Gateway Interface. It is the Python standard specification for communication between web servers (like Nginx/Apache) and Python applications (like Django). Gunicorn (Green Unicorn) is a production-ready, multi-worker WSGI HTTP server designed to handle concurrent requests in production.

**Q2: Why must we turn off `DEBUG` in production (`DEBUG = False`)?**
> **Answer**: If `DEBUG = True` in production, any unhandled error exposes sensitive information to the user—including database passwords, settings, secret keys, file paths, and full stack traces. Turning `DEBUG = False` hides internal implementation details and serves safe, user-friendly error pages.

**Q3: What does `python manage.py collectstatic` do?**
> **Answer**: In development, Django serves static files directly from each individual app's `static/` folder. In production, web servers require all static files to be collected in a single central directory. `collectstatic` scans all apps, gathers CSS, JS, and image files, and copies them into the directory defined by `STATIC_ROOT`.

**Q4: What is the purpose of the `Procfile`?**
> **Answer**: `Procfile` is a configuration file used by cloud platforms (Render, Heroku, Railway) to specify the exact command that starts the web application worker process (e.g. `web: gunicorn mysite.wsgi:application`).


## CRUD Operations (Hutch and Go)
- Create Shipment: `/shipments/create/`
- Read / List Shipments: `/shipments/`
- Update Shipment: `/shipments/<id>/edit/`
- Delete Shipment: `/shipments/<id>/delete/`
