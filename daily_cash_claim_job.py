
# Add to app.py - daily job to aggregate cash claim data
from apscheduler.schedulers.background import BackgroundScheduler
import atexit

def daily_cash_claim_aggregation():
    """Daily job to aggregate cash claim data for scoreboard"""
    try:
        from app import app, update_scoreboard_with_cash_claims
        from datetime import datetime, timezone, timedelta
        
        with app.app_context():
            # Process yesterday's data (today's data might not be complete)
            yesterday = datetime.now(timezone.utc).date() - timedelta(days=1)
            
            entry, created = update_scoreboard_with_cash_claims(yesterday)
            
            if created:
                print(f"Created new scoreboard entry for {yesterday}")
            else:
                print(f"Updated existing scoreboard entry for {yesterday}")
                
    except Exception as e:
        print(f"Error in daily cash claim aggregation: {e}")

# Schedule the job to run daily at 2 AM UTC
scheduler = BackgroundScheduler()
scheduler.add_job(
    func=daily_cash_claim_aggregation,
    trigger='cron',
    hour=2,
    minute=0,
    id='daily_cash_claim_aggregation'
)
scheduler.start()

# Shut down the scheduler when the app exits
atexit.register(lambda: scheduler.shutdown())
