import asyncio
import httpx
import logging
from datetime import datetime
from config import SERVICES, SCRAPE_INTERVAL_SECONDS
from scraper import scrape_service
from publisher import publish

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s"
)
log = logging.getLogger(__name__)

async def scrape_cycle(client: httpx.AsyncClient):
    """
    Scrape all services concurrently in one cycle.
    """
    log.info(f"Starting scrape cycle — {len(SERVICES)} services")

    # Fire all HTTP requests at the same time, don't wait for each one
    tasks = [scrape_service(client, service) for service in SERVICES]
    results = await asyncio.gather(*tasks)

    # Publish each result to SQS
    for result in results:
        success = publish(result)
        status = result["status"]
        service = result["service"]

        if success:
            log.info(f"  ✓ {service} ({status})")
        else:
            log.warning(f"  ✗ {service} — publish failed")

async def main():
    log.info("NetPulse Collector starting up")

    # Single shared HTTP client for the lifetime of the process
    # Connection pooling means we reuse TCP connections across scrape cycles
    async with httpx.AsyncClient() as client:
        while True:
            cycle_start = asyncio.get_event_loop().time()

            await scrape_cycle(client)

            # Sleep only the *remaining* time in the interval
            # If scraping took 1.2s and interval is 5s, sleep 3.8s
            elapsed = asyncio.get_event_loop().time() - cycle_start
            sleep_time = max(0, SCRAPE_INTERVAL_SECONDS - elapsed)
            log.info(f"Cycle complete in {elapsed:.2f}s — sleeping {sleep_time:.2f}s")
            await asyncio.sleep(sleep_time)

if __name__ == "__main__":
    asyncio.run(main())