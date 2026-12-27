FROM python:3.13-alpine
WORKDIR /app
RUN pip install --no-cache-dir paho-mqtt==2.1.0 tzdata
COPY weatherhome.py uploads.py bridge.py ./
CMD ["python", "-u", "bridge.py"]
