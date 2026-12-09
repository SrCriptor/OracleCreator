FROM python:3.11-slim

WORKDIR /app
COPY . .

RUN pip install --no-cache-dir -r requirements.txt

CMD sh -c "cp /etc/secrets/oracle_config.json /app/oracle_config.json 2>/dev/null || true; python3 -u app.py"
