FROM python:3.12-slim

# Prevent Python from writing .pyc files and enable unbuffered output
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1

WORKDIR /app

# System deps (for lxml and friends)
RUN apt-get update \
 && apt-get install -y --no-install-recommends \
      build-essential \
      libxml2-dev libxslt1-dev \
      ca-certificates \
 && rm -rf /var/lib/apt/lists/*

COPY requirements.txt ./
RUN python -m pip install --upgrade pip \
 && pip install -r requirements.txt \
 && pip install gunicorn

COPY . .

EXPOSE 8000
ENV PORT=8000

# Use gunicorn for production serving
CMD ["gunicorn", "-w", "3", "-b", "0.0.0.0:8000", "app:app", "--timeout", "60"]

