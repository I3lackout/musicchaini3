# Gunicorn Configuration

bind = "0.0.0.0:8000"  # Bind Gunicorn to all IP addresses on port 8000
workers = 3  # Number of workers to handle requests
accesslog = "/var/log/gunicorn/access.log"  # Path to access log
errorlog = "/var/log/gunicorn/error.log"  # Path to error log
loglevel = "info"  # Log level for Gunicorn (could be 'debug', 'info', 'warning', 'error')
daemon = True  # Daemonize the Gunicorn process (run in the background)
timeout = 120  # Timeout in seconds for worker requests
wsgi_app = 'app:app'  # Adjust based on your app's structure
