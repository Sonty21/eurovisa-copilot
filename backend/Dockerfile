FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PORT=8000 DATABASE_URL=sqlite:////data/career.db
WORKDIR /srv
COPY requirements.txt .
RUN --mount=type=secret,id=ca if [ -f /run/secrets/ca ]; then export PIP_CERT=/run/secrets/ca; fi; pip install --no-cache-dir -r requirements.txt && useradd --create-home --uid 10001 copilot && mkdir /data && chown copilot /data
COPY app/ app/
COPY scripts/ scripts/
COPY data/ data/
RUN chmod -R a+rX /srv/app /srv/scripts /srv/data
USER copilot
EXPOSE 8000
CMD ["sh","-c","exec uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1 --limit-concurrency 64"]
