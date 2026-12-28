FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src
COPY web_dist ./web_dist

ENV HOST=0.0.0.0
ENV PORT=8001
ENV RELOAD=false

EXPOSE 8001

CMD ["python", "src/main.py"]
