from __future__ import annotations

import random
import time
import pytest
from unittest import mock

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


class TestRetrySyncTransport:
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

    def test_retry_exhausted_raises_exception(self):
        request_count = 0

        def handler(request):
            nonlocal request_count
            request_count += 1
            return httpx.Response(503, content=b"Service Unavailable")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=2)
        client = httpx.Client(transport=transport, retry_config=retry_config)

        with pytest.raises(RuntimeError, match="Retry exhausted"):
            client.get("http://test")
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

    @mock.patch("httpx._transports.default.time.sleep")
    @mock.patch("httpx._transports.default.random.uniform", return_value=0)
    def test_backoff_delay(self, mock_uniform, mock_sleep):
        request_count = 0
        responses = [503, 503, 200]

        def handler(request):
            nonlocal request_count
            status_code = responses[request_count]
            request_count += 1
            return httpx.Response(status_code, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3, backoff_factor=0.1)
        client = httpx.Client(transport=transport, retry_config=retry_config)

        response = client.get("http://test")
        assert response.status_code == 200
        assert request_count == 3

        calls = [mock.call(0.2), mock.call(0.4)]
        mock_sleep.assert_has_calls(calls)

    def test_retry_on_connect_error(self):
        request_count = 0
        errors = [httpx.ConnectError("Connection failed"), httpx.ConnectError("Connection failed"), None]

        def handler(request):
            nonlocal request_count
            error = errors[request_count]
            request_count += 1
            if error:
                raise error
            return httpx.Response(200, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3)
        client = httpx.Client(transport=transport, retry_config=retry_config)

        response = client.get("http://test")
        assert response.status_code == 200
        assert request_count == 3

    def test_connect_error_exhausted_raises_exception(self):
        request_count = 0

        def handler(request):
            nonlocal request_count
            request_count += 1
            raise httpx.ConnectError("Connection failed")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=2)
        client = httpx.Client(transport=transport, retry_config=retry_config)

        with pytest.raises(httpx.ConnectError):
            client.get("http://test")
        assert request_count == 3

    def test_retry_on_connect_timeout(self):
        request_count = 0
        errors = [httpx.ConnectTimeout("Timeout"), httpx.ConnectTimeout("Timeout"), None]

        def handler(request):
            nonlocal request_count
            error = errors[request_count]
            request_count += 1
            if error:
                raise error
            return httpx.Response(200, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3)
        client = httpx.Client(transport=transport, retry_config=retry_config)

        response = client.get("http://test")
        assert response.status_code == 200
        assert request_count == 3

    def test_retry_on_network_error(self):
        request_count = 0
        errors = [httpx.NetworkError("Network error"), httpx.NetworkError("Network error"), None]

        def handler(request):
            nonlocal request_count
            error = errors[request_count]
            request_count += 1
            if error:
                raise error
            return httpx.Response(200, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3)
        client = httpx.Client(transport=transport, retry_config=retry_config)

        response = client.get("http://test")
        assert response.status_code == 200
        assert request_count == 3

    def test_transport_retry_config_param(self):
        request_count = 0
        responses = [503, 503, 200]

        def handler(request):
            nonlocal request_count
            status_code = responses[request_count]
            request_count += 1
            return httpx.Response(status_code, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3)
        client = httpx.Client(transport=transport)
        client._transport._retry_config = retry_config

        response = client.get("http://test")
        assert response.status_code == 200
        assert request_count == 3


class TestRetryAsyncTransport:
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
    async def test_retry_exhausted_raises_exception(self):
        request_count = 0

        async def handler(request):
            nonlocal request_count
            request_count += 1
            return httpx.Response(503, content=b"Service Unavailable")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=2)
        async with httpx.AsyncClient(transport=transport, retry_config=retry_config) as client:
            with pytest.raises(RuntimeError, match="Retry exhausted"):
                await client.get("http://test")
            assert request_count == 3

    @pytest.mark.asyncio
    @mock.patch("httpx._transports.default.asyncio.sleep")
    @mock.patch("httpx._transports.default.random.uniform", return_value=0)
    async def test_backoff_delay(self, mock_uniform, mock_sleep):
        request_count = 0
        responses = [503, 503, 200]

        async def handler(request):
            nonlocal request_count
            status_code = responses[request_count]
            request_count += 1
            return httpx.Response(status_code, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3, backoff_factor=0.1)
        async with httpx.AsyncClient(transport=transport, retry_config=retry_config) as client:
            response = await client.get("http://test")
            assert response.status_code == 200
            assert request_count == 3

            calls = [mock.call(0.2), mock.call(0.4)]
            mock_sleep.assert_has_calls(calls)

    @pytest.mark.asyncio
    async def test_retry_on_connect_error(self):
        request_count = 0
        errors = [httpx.ConnectError("Connection failed"), httpx.ConnectError("Connection failed"), None]

        async def handler(request):
            nonlocal request_count
            error = errors[request_count]
            request_count += 1
            if error:
                raise error
            return httpx.Response(200, content=b"OK")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=3)
        async with httpx.AsyncClient(transport=transport, retry_config=retry_config) as client:
            response = await client.get("http://test")
            assert response.status_code == 200
            assert request_count == 3

    @pytest.mark.asyncio
    async def test_connect_error_exhausted_raises_exception(self):
        request_count = 0

        async def handler(request):
            nonlocal request_count
            request_count += 1
            raise httpx.ConnectError("Connection failed")

        transport = httpx.MockTransport(handler)
        retry_config = RetryConfig(max_retries=2)
        async with httpx.AsyncClient(transport=transport, retry_config=retry_config) as client:
            with pytest.raises(httpx.ConnectError):
                await client.get("http://test")
            assert request_count == 3


class TestTransportRetryConfigBackwardsCompatibility:
    def test_retries_deprecation_warning(self):
        with pytest.warns(DeprecationWarning, match="retries.*deprecated"):
            transport = httpx.MockTransport(lambda r: httpx.Response(200))
            transport._retry_config = RetryConfig(max_retries=1)

    def test_retries_default_value(self):
        transport = httpx.MockTransport(lambda r: httpx.Response(200))
        assert transport._retry_config.max_retries == 0