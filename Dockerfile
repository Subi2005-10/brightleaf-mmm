# Brightleaf MMM: API + dashboard image
# Default: runs the API. Dashboard: override the command (see render.yaml / docker-compose.yml).
FROM python:3.12-slim

WORKDIR /app
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1

COPY requirements-app.txt .
RUN pip install --no-cache-dir -r requirements-app.txt

# Only what the services need: code, saved model and the weekly dataset
COPY src/optimizer.py src/optimizer.py
COPY app/ app/
COPY .streamlit/ .streamlit/
COPY models/ models/
COPY data/processed_data/ data/processed_data/
COPY data/synthetic_data/lift_tests.csv data/synthetic_data/

EXPOSE 8000 8501
# Render and other hosts pass the port in $PORT
CMD ["sh", "-c", "uvicorn app.api:app --host 0.0.0.0 --port ${PORT:-8000}"]
