FROM python:3.12-slim
COPY requirements.txt /opt/
RUN pip install --no-cache-dir -r /opt/requirements.txt
COPY --chmod=644 harness.py /opt/
USER 65532:65532
WORKDIR /work
ENTRYPOINT ["python","-IB","/opt/harness.py"]
