FROM python:3.11.14-slim-bookworm
WORKDIR /srv/moonsentry
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY requirements.lock ./
RUN pip install --no-cache-dir --disable-pip-version-check -r requirements.lock \
    && pip check \
    && groupadd --gid 10001 moon && useradd --uid 10001 --gid moon --no-create-home moon \
    && mkdir /var/lib/moonsentry && chown moon:moon /var/lib/moonsentry
COPY packages ./packages
COPY services ./services
COPY db/migrations ./db/migrations
COPY db/manage.py ./db/manage.py
COPY fixtures/demo-policy.json fixtures/demo-suite.json fixtures/hosted-smoke.json ./fixtures/
COPY moonsentry-assets/MoonSentry-Final.png ./moonsentry-assets/MoonSentry-Final.png
USER 10001:10001
EXPOSE 8445
CMD ["python", "-m", "uvicorn", "services.api.main:app", "--host", "0.0.0.0", "--port", "8445", "--no-access-log", "--ssl-certfile", "/run/moonsentry/tls.crt", "--ssl-keyfile", "/run/moonsentry/tls.key"]
