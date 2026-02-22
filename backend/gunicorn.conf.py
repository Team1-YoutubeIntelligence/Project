bind = "127.0.0.1:31337"
workers = 3
worker_class = "sync"
timeout = 30
keepalive = 2
errorlog = "/data/logs/gunicorn-error.log"
accesslog = "/data/logs/gunicorn-access.log"
loglevel = "info"
