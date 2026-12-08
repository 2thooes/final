FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY db.py app.py ./

ENV CHAT_DB_PATH=/data/chatroom.db
ENV SERVER_HOST=0.0.0.0
ENV SERVER_PORT=5000

EXPOSE 5000

CMD ["python", "app.py"]