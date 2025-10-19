#!/bin/bash
# Install PM2 for process monitoring
npm install pm2 -g

# Start the backend application with PM2
pm2 start app.js --name "backend"

# Enable log monitoring
pm2 logs backend

echo "PM2 monitoring setup completed."