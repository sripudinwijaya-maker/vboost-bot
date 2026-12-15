FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PLAYWRIGHT_BROWSERS_PATH=/ms-playwright
WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt \
 && playwright install --only-shell chromium \
 && playwright install-deps chromium \
 && rm -rf /var/lib/apt/lists/*
COPY app.py .
CMD ["python", "app.py"]
