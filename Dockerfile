FROM python:3.11-slim

WORKDIR /app
COPY . /app
ENV PYTHONPATH=/app/src
EXPOSE 24603
CMD ["python3", "-m", "rowledger", "--db", "/data/baggage.db", "serve", "--host", "0.0.0.0", "--port", "24603"]

