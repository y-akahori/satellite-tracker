
#!/bin/bash

echo "Starting Satellite Tracker..."
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload