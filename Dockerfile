FROM python:3.12-slim
WORKDIR /opt/twiggy
COPY backend/pyproject.toml /opt/twiggy/backend/pyproject.toml
COPY backend/requirements.lock.txt /opt/twiggy/backend/requirements.lock.txt
COPY backend/app /opt/twiggy/backend/app
RUN pip install --no-cache-dir -c backend/requirements.lock.txt ./backend
COPY backend /opt/twiggy/backend
COPY data /opt/twiggy/data
WORKDIR /opt/twiggy/backend
ENV PYTHONUNBUFFERED=1
EXPOSE 8000
CMD ["sh","-c","alembic upgrade head && python -m scripts.seed && uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --timeout-graceful-shutdown 5"]
