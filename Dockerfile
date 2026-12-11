FROM python:3.12-slim
WORKDIR /app
ENV PYTHONPATH=/app/src PYTHONDONTWRITEBYTECODE=1
COPY src /app/src
RUN mkdir -p /app/.data && chown 10001 /app/.data
USER 10001
ENTRYPOINT ["python", "-m", "smriti"]
CMD ["--db", ".data/demo.sqlite3", "--namespace", "demo", "demo"]
