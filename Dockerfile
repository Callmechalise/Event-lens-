FROM python:3.14-slim
WORKDIR /app
# pydub opens the booth's WebM recordings with ffmpeg.
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY app.py report.py settings.json ./
COPY static static
# 0.0.0.0 is needed inside a container. compose.yaml keeps the port closed to other computers.
CMD ["uvicorn", "app:app", "--host", "0.0.0.0", "--port", "8000"]
