FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 \
    PORT=8080 \
    UPLOAD_DIR=/tmp/uploads

WORKDIR /app

COPY services/requirements.txt ./services/requirements.txt
# Keep bytecode compilation enabled so cold starts load precompiled .pyc files
# instead of re-parsing site-packages and app modules from source.
RUN pip install --no-cache-dir -r services/requirements.txt

COPY services/ ./services/

RUN python -m compileall -q services \
    && useradd --create-home --shell /bin/bash appuser \
    && mkdir -p /tmp/uploads \
    && chown -R appuser:appuser /app /tmp/uploads

USER appuser

EXPOSE 8080

CMD ["uvicorn", "services.server:app", "--host", "0.0.0.0", "--port", "8080"]
