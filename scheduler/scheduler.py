import os
import django
import schedule
import time
import sys

# Add the project root directory to the Python path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.append(PROJECT_ROOT)

# Set up Django environment
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'WEEMA.settings')  # Updated this line
django.setup()

from jobs import deactivate_old_records  # Updated import

# Schedule the job every day at 2:00 AM
schedule.every().day.at("02:00").do(deactivate_old_records)

print("Scheduler started. Waiting for jobs...")

while True:
    schedule.run_pending()
    time.sleep(60)  # Check every minute