threads 5, 5
workers 0
bind "tcp://127.0.0.1:#{ENV.fetch('PORT')}?backlog=1024"
environment "production"
quiet
