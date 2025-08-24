# Railway-ready Dockerfile for Pa Merak (FastAPI)
FROM python:3.12-slim

# Prevent Python from buffering stdout/stderr
ENV PYTHONUNBUFFERED=1

# Set a sensible workdir INSIDE the backend folder so relative paths (SQLite, templates) work
WORKDIR /app/backend

# System deps (optional but useful)
RUN apt-get update && apt-get install -y --no-install-recommends         build-essential     && rm -rf /var/lib/apt/lists/*

# Copy backend code
COPY backend /app/backend

# Install Python deps
RUN pip install --no-cache-dir -r requirements.txt

# Railway provides $PORT; default to 8080 for local runs
ENV PORT=8080

# Expose for local clarity (Railway sets networking automatically)
EXPOSE 8080

# Start the FastAPI server
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "${PORT}"]
