import httpx
import time
from datetime import datetime, timezone
from config import METRICS_PATH, REQUEST_TIMEOUT_SECONDS

async def scrape_service(client: httpx.AsyncClient, service: dict) -> dict:
    """
    Scrape one service. Always returns a dict — never raises.
    If the service is down, returns a result with status='unreachable'.
    """
    name = service["name"]
    url = f"{service['url']}{METRICS_PATH}"
    scraped_at = datetime.now(timezone.utc).isoformat()

    try:
        start = time.perf_counter()
        response = await client.get(url, timeout=REQUEST_TIMEOUT_SECONDS)
        collector_latency_ms = (time.perf_counter() - start) * 1000

        response.raise_for_status()  # raises for 4xx/5xx
        metrics = response.json()

        return {
            "service": name,
            "scraped_at": scraped_at,
            "status": "ok",
            "collector_latency_ms": round(collector_latency_ms, 2),
            "metrics": metrics,
        }

    except httpx.TimeoutException:
        return {
            "service": name,
            "scraped_at": scraped_at,
            "status": "timeout",
            "metrics": None,
        }

    except httpx.HTTPStatusError as e:
        return {
            "service": name,
            "scraped_at": scraped_at,
            "status": f"http_error_{e.response.status_code}",
            "metrics": None,
        }

    except Exception as e:
        return {
            "service": name,
            "scraped_at": scraped_at,
            "status": "unreachable",
            "error": str(e),
            "metrics": None,
        }           
            
        