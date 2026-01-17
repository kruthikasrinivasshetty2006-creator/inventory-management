# test_daily.py
import logging

# Show all logs in console
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

from alerts import alert_system

print("=" * 50)
print("STARTING DAILY ALERT CHECK TEST")
print("=" * 50)

# Run the check
alert_system.run_daily_check()

print("=" * 50)
print("TEST COMPLETED - Check your email!")
print("=" * 50)