FROM python:3.11-slim

# Set the working directory inside the container
WORKDIR /app

# Copy requirements and install them first (this is faster for builds)
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy your actual application code
COPY . .

# Expose the ports your app uses
EXPOSE 8000 8001

# Command to run the application
CMD ["python3", "app.py"]
