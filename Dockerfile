# agent-evalkit 服务镜像：核心零依赖 + FastAPI 薄封装
# 构建：docker build -t agent-evalkit .
# 运行：docker run --rm -p 8000:8000 -e OPENAI_BASE_URL=... -e AGENT_MODEL=... agent-evalkit
FROM python:3.12-slim

WORKDIR /app
COPY evalkit/ ./evalkit/
COPY service/ ./service/
COPY evals/ ./evals/
COPY service/requirements.txt ./requirements-service.txt
RUN pip install --no-cache-dir -r requirements-service.txt

ENV PORT=8000
EXPOSE 8000
CMD ["sh", "-c", "uvicorn service.app:app --host 0.0.0.0 --port ${PORT}"]
