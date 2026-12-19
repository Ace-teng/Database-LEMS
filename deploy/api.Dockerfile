FROM python:3.12-slim
WORKDIR /app
COPY src/backend/requirements.txt .
RUN pip install --timeout 90 --no-cache-dir -r requirements.txt
COPY src/backend/ src/backend/
COPY database/ database/
COPY deploy/*.py deploy/
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
USER 10001
CMD ["python","-m","deploy.start"]
