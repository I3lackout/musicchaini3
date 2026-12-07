# blockchain_runner.py
import time
import logging
from extensions import db
from phantom_detector import verify_blockchain_and_repair

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s [%(levelname)s] %(message)s'
)

def run_phantom_monitor():
    """
    Continuously monitor blockchain for phantom blocks and attempt auto-repair.
    Runs roughly every 3 seconds.
    """
    while True:
        try:
            logging.info("🔍 Starting blockchain verification cycle...")
            verify_blockchain_and_repair(db.session)
        except Exception as e:
            logging.error(f"Error during blockchain verification: {e}")
            db.session.rollback()
        time.sleep(3)


if __name__ == "__main__":
    logging.info("👻 Starting Phantom Blockchain Monitor...")
    run_phantom_monitor()
