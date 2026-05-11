FROM python:3.11-slim

WORKDIR /app
ARG CACHEBUST=1

COPY requirements.txt .
COPY main.py .

RUN apt-get update && \
    apt-get install -y git && \
    rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir -r requirements.txt
RUN pip install --no-cache-dir git+https://github.com/mahrtayyab/tweety.git

EXPOSE 8000

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
