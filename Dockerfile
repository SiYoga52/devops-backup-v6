FROM python:3.12-slim
WORKDIR /app
COPY db.py demo.sh job.sh ./
ENV V6_ROOT=/state PYTHONDONTWRITEBYTECODE=1
USER 10001:10001
ENTRYPOINT ["bash", "job.sh"]
