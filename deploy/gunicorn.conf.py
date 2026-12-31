# Gunicorn production configuration for CraveCloud Flask API
import multiprocessing

bind = "127.0.0.1:5000"
workers = min(4, max(2, multiprocessing.cpu_count()))
worker_class = "gthread"
threads = 2
timeout = 60
graceful_timeout = 30
keepalive = 5

# Log to stdout/stderr so systemd journald captures all logs without leaking secrets
accesslog = "-"
errorlog = "-"
loglevel = "info"
access_log_format = '%(h)s %(l)s %(u)s %(t)s "%(r)s" %(s)s %(b)s "%(f)s" %(D)s'

limit_request_line = 4094
limit_request_fields = 100
limit_request_field_size = 8190
