FROM python:3.15-slim

WORKDIR /app

COPY wine-tracker/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY wine-tracker/app/ .

VOLUME /data
ENV DATA_DIR=/data/wine-tracker

EXPOSE 5050
CMD ["python3", "app.py"]
