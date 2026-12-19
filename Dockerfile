# Adaptive CVaR Barrier Functions (IROS 2025) - headless CPU demo
#
# Build:
#   docker build -t osrr/lawliet9666__adaptive-cvar-barrier-function:demo .
# Run the demo (both bundled scenarios, three controllers each, compared with
# the metrics JSON files shipped in config/*/figures):
#   docker run --rm --cpus=3 osrr/lawliet9666__adaptive-cvar-barrier-function:demo
# Options (environment variables):
#   DEMO_SCENARIOS="one_obs 20obs"   scenarios to run
#   DEMO_SAVE_GIF=1                  also write the GIF animations (slow)
#   DEMO_OUT=/out                    output directory (default: a temp dir)
# Upstream usage inside the container:
#   docker run --rm -it osrr/lawliet9666__adaptive-cvar-barrier-function:demo \
#     python main.py --ctrl-type adap_cvarbf --htype dist_cone
FROM python:3.9-slim-bookworm

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MPLBACKEND=Agg \
    MAKEFLAGS=-j3

WORKDIR /opt/acvarbf
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .

RUN useradd --create-home --uid 1000 demo && chown -R demo:demo /opt/acvarbf
USER demo

CMD ["python", "docker/run_demo.py"]
