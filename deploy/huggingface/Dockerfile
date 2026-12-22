# Hugging Face Space (Docker SDK) for the FYP Portal API.
# The Space holds only this file and README.md; the code is pulled from GitHub at build
# time, so "Factory rebuild" in the Space settings deploys the latest main branch.
FROM python:3.12-slim

RUN useradd -m -u 1000 user
USER user
ENV HOME=/home/user PATH=/home/user/.local/bin:$PATH PYTHONUNBUFFERED=1
WORKDIR /home/user

ADD --chown=user https://github.com/samiullahdilshad440-cyber/project_management_system/archive/refs/heads/main.tar.gz /tmp/src.tar.gz
RUN tar -xzf /tmp/src.tar.gz -C /tmp \
 && mv /tmp/project_management_system-main/server /home/user/app \
 && rm -rf /tmp/src.tar.gz /tmp/project_management_system-main

WORKDIR /home/user/app
RUN pip install --no-cache-dir --user -r requirements.txt

EXPOSE 7860
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "7860", "--proxy-headers", "--forwarded-allow-ips", "*"]
