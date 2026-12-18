FROM python:3.12-slim
WORKDIR /app
COPY server.py supervisor.py metrics.py backup.py restore.py horizon_api.py .
COPY web/ web/
USER 65532:65532
ENV TSACHI_BIND=0.0.0.0
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=5s --retries=3 CMD ["python3","-c","import os,urllib.request as u;u.urlopen('http://127.0.0.1:'+(os.getenv('TSACHI_PORT') or os.getenv('NOVA_PORT') or '8080')+'/health',timeout=3)"]
CMD ["python3","server.py"]
