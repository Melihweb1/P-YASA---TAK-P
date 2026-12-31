FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIYASA_HOST=0.0.0.0 \
    PIYASA_PORT=8080

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY assets.py db.py turso_adapter.py security.py fetcher.py funds.py paper_trader.py analyzer.py coin_scanner.py crosscheck.py alarms.py news.py backtest.py server.py ./
COPY web ./web

RUN mkdir -p /app/data
VOLUME ["/app/data"]

EXPOSE 8080

CMD ["sh", "-c", "PIYASA_PORT=${PORT:-8080} python server.py"]
