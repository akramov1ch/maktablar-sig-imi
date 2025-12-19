FROM python:3.11-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

# To'g'ridan-to'g'ri pythonni ishga tushiramiz
CMD ["python", "-m", "bot.main"]