FROM python:3.11-slim

WORKDIR /app

RUN apt-get update && apt-get install -y --no-install-recommends \
    postgresql-client \
    && rm -rf /var/lib/apt/lists/*

COPY requriments.txt .

RUN pip install --no-cache-dir --upgrade pip \
    && pip install --no-cache-dir -r requriments.txt

COPY . .

RUN mkdir -p exports logs

EXPOSE 8001

CMD ["uvicorn", "web_app:app", "--host", "0.0.0.0", "--port", "8001"]
