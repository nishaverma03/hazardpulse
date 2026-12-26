FROM python:3.12-slim
RUN pip install --no-cache-dir streamlit==1.40.2 pandas==2.2.3 psycopg2-binary==2.9.10
COPY app.py /app.py
CMD ["streamlit", "run", "/app.py", "--server.address=0.0.0.0"]
