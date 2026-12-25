FROM mcr.microsoft.com/playwright/python:v1.49.0-noble
RUN pip install --no-cache-dir playwright==1.49.0
COPY monitor.py /app/monitor.py
ENV HOME=/tmp
USER pwuser
ENTRYPOINT ["python","/app/monitor.py"]
