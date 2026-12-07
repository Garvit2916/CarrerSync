FROM node:24-bookworm-slim AS frontend
WORKDIR /build
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci
COPY frontend/ ./
RUN npm run build

FROM python:3.12-slim-bookworm
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000
WORKDIR /app

COPY requirements.txt ./
RUN pip install --no-cache-dir -r requirements.txt \
    && python -m spacy download en_core_web_sm

COPY app/ ./app/
COPY main.py ./
COPY --from=frontend /build/dist ./frontend/dist

EXPOSE 8000
CMD ["sh", "-c", "exec uvicorn app.api.app:app --host 0.0.0.0 --port ${PORT} --workers 1 --no-access-log"]
