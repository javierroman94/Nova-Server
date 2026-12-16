FROM python:3.12-slim
WORKDIR /app
COPY server.py supervisor.py metrics.py backup.py horizon_api.py host_runtime.py nova_host.py .
COPY web/ web/
USER 65532:65532
ENV NOVA_BIND=0.0.0.0
EXPOSE 8080
CMD ["python3","server.py"]
