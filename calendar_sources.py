"""Retrieve public calendar data from the configured official sources."""

import time
from urllib.error import URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen


def fetch(url, hosts):
    def validate(value):
        parts = urlsplit(value)
        if parts.scheme != "https" or parts.netloc not in hosts:
            raise ValueError(f"不支持的来源：{value}")

    validate(url)
    for attempt in range(3):
        try:
            request = Request(url, headers={"User-Agent": "ChinaCalendar/1.0"})
            with urlopen(request, timeout=20) as response:
                validate(response.url)
                return response.read().decode("utf-8-sig")
        except (URLError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2 ** attempt)
