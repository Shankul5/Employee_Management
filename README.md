# Employee Management

A Django application for managing employee records, departments, designations, attendance, leave, salaries, and employee documents.

## Run locally

1. Install Python and create a virtual environment.
2. From the `newProject` directory, install the dependencies:

   ```bash
   python -m pip install -r ../requirements.txt
   ```

3. Apply database migrations and create an admin account:

   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   ```

4. Start the development server:

   ```bash
   python manage.py runserver
   ```

The application will be available at `http://127.0.0.1:8000/`.

## Configuration

Set `DJANGO_SECRET_KEY` in the environment before deploying. The built-in fallback key is for local development only. Do not use `DEBUG=True` in production.

The local SQLite database and uploaded employee files are excluded from Git because they may contain private employee information. Create a fresh database with `python manage.py migrate` and add files locally as needed.
