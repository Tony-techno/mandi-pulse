FROM python:3.12-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
WORKDIR /app
COPY serving/requirements.txt requirements.txt
RUN pip install --no-cache-dir -r requirements.txt
COPY serving/__init__.py serving/api.py serving/predict.py serving/
RUN useradd --create-home --uid 10001 app
USER app
ENV MODEL_PATH=/app/state/model.json INPUTS_PATH=/app/state/latest_inputs.json
EXPOSE 8000
HEALTHCHECK --interval=30s --timeout=5s --start-period=10s --retries=3 CMD python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/health', timeout=3)"
CMD ["uvicorn", "serving.api:create_app", "--factory", "--host", "0.0.0.0", "--port", "8000"]
