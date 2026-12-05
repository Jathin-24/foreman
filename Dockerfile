FROM python:3.12-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
RUN useradd --create-home --uid 10001 foreman && mkdir /data && chown foreman /data
COPY --chown=foreman . .
USER foreman
ENV HOST=0.0.0.0 PORT=8000 FOREMAN_HOME=/data
VOLUME /data
EXPOSE 8000
# One process owns the agent and its SQLite state. Do not add --workers.
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s CMD python -c "import os,urllib.request;urllib.request.urlopen('http://localhost:%s/api/ready' % os.environ.get('PORT','8000'))" || exit 1
CMD ["python", "-m", "api.app"]
