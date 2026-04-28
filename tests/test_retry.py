from __future__ import annotations

import time
import pytest

import httpx
from httpx import RetryConfig


class TestRetryConfig:
    def test_default_retry_config(self):
        config = RetryConfig()
        assert config.max_retries == 0
        assert config.retry_status_codes == (500, 502, 503, 504)
        assert config.backoff_factor == 1.0

    def test_custom_retry_config(self):
        config = RetryConfig(
            max_retries=3,
            retry_status_codes=[500, 503],
            backoff_factor=2.0,
        )
        assert config.max_retries == 3
        assert config.retry_status_codes == [500, 503]
        assert config.backoff_factor == 2.0

    def test_backoff_time(self):
        config = RetryConfig(backoff_factor=1.0)
        assert config.get_backoff_time(0) == 1.0
        assert config.get_backoff_time(1) == 2.0
        assert config.get_backoff_time(2) == 4.0
        assert config.get_backoff_time(3) == 8.0

    def test_backoff_time_with_factor(self):
        config = RetryConfig(backoff_factor=0.5)
        assert config.get_backoff_time(0) == 0.5
        assert config.get_backoff_time(1) == 1.0
        assert config.get_backoff_time(2) == 2.0


class TestRetrySync:
    def test_no_retry_on_success(self):
        request_count = 0

        def handler(request):
            nonlocal request_count
            request_count += 1
            return httpx.Response(200, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3)
        client = httpx.Client(transport=transport, retry_config=retry_config)

        response = client.get("http://test")
        assert response.status_code == 200
        assert request_count == 1

    def test_retry_on_5xx(self):
        request_count = 0
        responses = [503, 503, 200]

        def handler(request):
            nonlocal request_count
            status_code = responses[request_count]
            request_count += 1
            return httpx.Response(status_code, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3)
        client = httpx.Client(transport=transport, retry_config=retry_config)

        response = client.get("http://test")
        assert response.status_code == 200
        assert request_count == 3

    def test_retry_exhausted(self):
        request_count = 0

        def handler(request):
            nonlocal request_count
            request_count += 1
            return httpx.Response(503, content=b"Service Unavailable")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=2)
        client = httpx.Client(transport=transport, retry_config=retry_config)

        response = client.get("http://test")
        assert response.status_code == 503
        assert request_count == 3

    def test_no_retry_on_non_retryable_status(self):
        request_count = 0

        def handler(request):
            nonlocal request_count
            request_count += 1
            return httpx.Response(400, content=b"Bad Request")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3)
        client = httpx.Client(transport=transport, retry_config=retry_config)

        response = client.get("http://test")
        assert response.status_code == 400
        assert request_count == 1

    def test_custom_retry_status_codes(self):
        request_count = 0
        responses = [429, 429, 200]

        def handler(request):
            nonlocal request_count
            status_code = responses[request_count]
            request_count += 1
            return httpx.Response(status_code, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3, retry_status_codes=[429])
        client = httpx.Client(transport=transport, retry_config=retry_config)

        response = client.get("http://test")
        assert response.status_code == 200
        assert request_count == 3

    def test_backoff_delay(self):
        request_count = 0
        responses = [503, 503, 200]
        timestamps = []

        def handler(request):
            nonlocal request_count
            timestamps.append(time.time())
            status_code = responses[request_count]
            request_count += 1
            return httpx.Response(status_code, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3, backoff_factor=0.1)
        client = httpx.Client(transport=transport, retry_config=retry_config)

        response = client.get("http://test")
        assert response.status_code == 200
        assert request_count == 3

        if len(timestamps) >= 3:
            first_delay = timestamps[1] - timestamps[0]
            second_delay = timestamps[2] - timestamps[1]
            assert first_delay >= 0.1
            assert second_delay >= 0.2


class TestRetryAsync:
    @pytest.mark.asyncio
    async def test_no_retry_on_success(self):
        request_count = 0

        async def handler(request):
            nonlocal request_count
            request_count += 1
            return httpx.Response(200, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3)
        async with httpx.AsyncClient(transport=transport, retry_config=retry_config) as client:
            response = await client.get("http://test")
            assert response.status_code == 200
            assert request_count == 1

    @pytest.mark.asyncio
    async def test_retry_on_5xx(self):
        request_count = 0
        responses = [503, 503, 200]

        async def handler(request):
            nonlocal request_count
            status_code = responses[request_count]
            request_count += 1
            return httpx.Response(status_code, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3)
        async with httpx.AsyncClient(transport=transport, retry_config=retry_config) as client:
            response = await client.get("http://test")
            assert response.status_code == 200
            assert request_count == 3

    @pytest.mark.asyncio
    async def test_retry_exhausted(self):
        request_count = 0

        async def handler(request):
            nonlocal request_count
            request_count += 1
            return httpx.Response(503, content=b"Service Unavailable")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=2)
        async with httpx.AsyncClient(transport=transport, retry_config=retry_config) as client:
            response = await client.get("http://test")
            assert response.status_code == 503
            assert request_count == 3