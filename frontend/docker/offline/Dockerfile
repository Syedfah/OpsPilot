FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /frontend

COPY server.py /frontend/server.py
COPY dist/ /frontend/dist/

USER 10001:10001

EXPOSE 8080

HEALTHCHECK --interval=30s --timeout=5s --start-period=10s \
    CMD python -c "import urllib.request; urllib.request.urlopen('http://127.0.0.1:8080/frontend-health', timeout=3)"

CMD ["python", "/frontend/server.py"]
