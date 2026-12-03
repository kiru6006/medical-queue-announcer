"""Locust pilot load test profile for Medicall Queue.

Run against a local/staging instance:
  uv run locust -f tests/load/locustfile.py --host http://localhost:8000 \
      --headless -u 30 -r 5 -t 60s
"""

from locust import HttpUser, between, task


class ClinicPilotUser(HttpUser):
    wait_time = between(0.5, 2.0)

    @task(5)
    def health_check(self) -> None:
        self.client.get("/healthz", name="/healthz")

    @task(3)
    def readiness_check(self) -> None:
        self.client.get("/readyz", name="/readyz")

    @task(2)
    def metrics_scrape(self) -> None:
        self.client.get("/metrics", name="/metrics")
