FROM python:3.12.15-slim
WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt
COPY src/ .
COPY tests/ tests/
CMD ["uvicorn", "backend:app", "--host", "0.0.0.0", "--port", "8000"]