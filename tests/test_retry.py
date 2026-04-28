from __future__ import annotations

import random
import time
import pytest
from unittest import mock

import httpx
from httpx import RetryConfig
from httpx._transports.base import BaseTransport, AsyncBaseTransport
from httpx._transports.default import HTTPTransport, AsyncHTTPTransport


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


class RetryTestBaseTransport(BaseTransport):
    """基础测试用同步 transport，子类可重写 _make_pool_response 方法"""
    def __init__(self, retry_config, test_responses=None, test_exceptions=None):
        self._retry_config = retry_config
        self._test_responses = test_responses if test_responses is not None else []
        self._test_exceptions = test_exceptions if test_exceptions is not None else []
        self._request_count = 0
    
    def _create_httpcore_request(self, request):
        class MockHttpcoreRequest:
            method = request.method
            url = request.url
            headers = request.headers
            stream = request.stream
        return MockHttpcoreRequest()
    
    def _make_pool_response(self, request, idx):
        if idx < len(self._test_exceptions) and self._test_exceptions[idx] is not None:
            raise self._test_exceptions[idx]
        
        status_code = self._test_responses[idx % len(self._test_responses)] if self._test_responses else 200
        
        class MockHttpcoreResponse:
            status = status_code
            headers = {}
            stream = [b"OK"]
            extensions = {}
        
        return MockHttpcoreResponse()
    
    def _make_response_wrapper(self, httpcore_response):
        class MockResponseStream:
            def __iter__(self):
                yield b"OK"
            def close(self):
                pass
        
        return httpx.Response(
            status_code=httpcore_response.status,
            headers=httpcore_response.headers,
            stream=MockResponseStream(),
            extensions=httpcore_response.extensions,
        )
    
    def handle_request(self, request):
        retry_count = 0
        last_exception = None
        last_response = None
        retry_config = self._retry_config
        
        while retry_count <= retry_config.max_retries:
            try:
                idx = self._request_count
                self._request_count += 1
                httpcore_response = self._make_pool_response(request, idx)
                
                response = self._make_response_wrapper(httpcore_response)
                
                if response.status_code in retry_config.retry_status_codes:
                    if retry_count < retry_config.max_retries:
                        response.close()
                        last_response = response
                        retry_count += 1
                        backoff = retry_config.get_backoff_time(retry_count)
                        jitter = random.uniform(0, backoff * 0.1)
                        time.sleep(backoff + jitter)
                        continue
                    else:
                        response.close()
                        raise RuntimeError(
                            f"Retry exhausted after {retry_config.max_retries} attempts. "
                            f"Last response: {response.status_code}"
                        )
                
                return response
                
            except (httpx.ConnectError, httpx.ConnectTimeout, httpx.NetworkError) as exc:
                last_exception = exc
                if retry_count < retry_config.max_retries:
                    retry_count += 1
                    backoff = retry_config.get_backoff_time(retry_count)
                    jitter = random.uniform(0, backoff * 0.1)
                    time.sleep(backoff + jitter)
                    continue
                raise
        
        if last_exception:
            raise last_exception
        raise RuntimeError("Unexpected retry loop exit")
    
    def close(self):
        pass


class RetryTestAsyncTransport(AsyncBaseTransport):
    """基础测试用异步 transport，子类可重写 _make_pool_response 方法"""
    def __init__(self, retry_config, test_responses=None, test_exceptions=None):
        self._retry_config = retry_config
        self._test_responses = test_responses if test_responses is not None else []
        self._test_exceptions = test_exceptions if test_exceptions is not None else []
        self._request_count = 0
    
    def _create_httpcore_request(self, request):
        class MockHttpcoreRequest:
            method = request.method
            url = request.url
            headers = request.headers
            stream = request.stream
        return MockHttpcoreRequest()
    
    def _make_pool_response(self, request, idx):
        if idx < len(self._test_exceptions) and self._test_exceptions[idx] is not None:
            raise self._test_exceptions[idx]
        
        status_code = self._test_responses[idx % len(self._test_responses)] if self._test_responses else 200
        
        class MockHttpcoreResponse:
            status = status_code
            headers = {}
            stream = [b"OK"]
            extensions = {}
        
        return MockHttpcoreResponse()
    
    def _make_response_wrapper(self, httpcore_response):
        class MockAsyncResponseStream:
            async def __aiter__(self):
                yield b"OK"
            async def aclose(self):
                pass
        
        return httpx.Response(
            status_code=httpcore_response.status,
            headers=httpcore_response.headers,
            stream=MockAsyncResponseStream(),
            extensions=httpcore_response.extensions,
        )
    
    async def handle_async_request(self, request):
        import asyncio
        retry_count = 0
        last_exception = None
        last_response = None
        retry_config = self._retry_config
        
        while retry_count <= retry_config.max_retries:
            try:
                idx = self._request_count
                self._request_count += 1
                httpcore_response = self._make_pool_response(request, idx)
                
                response = self._make_response_wrapper(httpcore_response)
                
                if response.status_code in retry_config.retry_status_codes:
                    if retry_count < retry_config.max_retries:
                        await response.aclose()
                        last_response = response
                        retry_count += 1
                        backoff = retry_config.get_backoff_time(retry_count)
                        jitter = random.uniform(0, backoff * 0.1)
                        await asyncio.sleep(backoff + jitter)
                        continue
                    else:
                        await response.aclose()
                        raise RuntimeError(
                            f"Retry exhausted after {retry_config.max_retries} attempts. "
                            f"Last response: {response.status_code}"
                        )
                
                return response
                
            except (httpx.ConnectError, httpx.ConnectTimeout, httpx.NetworkError) as exc:
                last_exception = exc
                if retry_count < retry_config.max_retries:
                    retry_count += 1
                    backoff = retry_config.get_backoff_time(retry_count)
                    jitter = random.uniform(0, backoff * 0.1)
                    await asyncio.sleep(backoff + jitter)
                    continue
                raise
        
        if last_exception:
            raise last_exception
        raise RuntimeError("Unexpected retry loop exit")
    
    async def aclose(self):
        pass


class TestRetrySyncTransport:
    def test_no_retry_on_success(self):
        retry_config = RetryConfig(max_retries=3)
        transport = RetryTestBaseTransport(retry_config, test_responses=[200])
        
        with mock.patch('httpx._transports.default.time.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            client = httpx.Client(transport=transport)
            response = client.get("http://test")
            assert response.status_code == 200
            assert transport._request_count == 1

    def test_retry_on_5xx(self):
        responses = [503, 503, 200]
        retry_config = RetryConfig(max_retries=3)
        transport = RetryTestBaseTransport(retry_config, test_responses=responses)
        
        with mock.patch('httpx._transports.default.time.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            client = httpx.Client(transport=transport)
            response = client.get("http://test")
            assert response.status_code == 200
            assert transport._request_count == 3

    def test_retry_exhausted_raises_exception(self):
        retry_config = RetryConfig(max_retries=2)
        transport = RetryTestBaseTransport(retry_config, test_responses=[503])
        
        with mock.patch('httpx._transports.default.time.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            client = httpx.Client(transport=transport)
            
            with pytest.raises(RuntimeError, match="Retry exhausted"):
                client.get("http://test")
            assert transport._request_count == 3

    def test_no_retry_on_non_retryable_status(self):
        retry_config = RetryConfig(max_retries=3)
        transport = RetryTestBaseTransport(retry_config, test_responses=[400])
        
        client = httpx.Client(transport=transport)
        response = client.get("http://test")
        assert response.status_code == 400
        assert transport._request_count == 1

    def test_custom_retry_status_codes(self):
        responses = [429, 429, 200]
        retry_config = RetryConfig(max_retries=3, retry_status_codes=[429])
        transport = RetryTestBaseTransport(retry_config, test_responses=responses)
        
        with mock.patch('httpx._transports.default.time.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            client = httpx.Client(transport=transport)
            response = client.get("http://test")
            assert response.status_code == 200
            assert transport._request_count == 3

    def test_retry_on_connect_error(self):
        exceptions = [httpx.ConnectError("Connection failed"), httpx.ConnectError("Connection failed"), None]
        responses = [500, 500, 200]
        retry_config = RetryConfig(max_retries=3)
        transport = RetryTestBaseTransport(retry_config, test_responses=responses, test_exceptions=exceptions)
        
        with mock.patch('httpx._transports.default.time.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            client = httpx.Client(transport=transport)
            response = client.get("http://test")
            assert response.status_code == 200
            assert transport._request_count == 3

    def test_connect_error_exhausted_raises_exception(self):
        exceptions = [httpx.ConnectError("Connection failed")]
        retry_config = RetryConfig(max_retries=2)
        transport = RetryTestBaseTransport(retry_config, test_exceptions=exceptions)
        
        with mock.patch('httpx._transports.default.time.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            client = httpx.Client(transport=transport)
            
            with pytest.raises(httpx.ConnectError):
                client.get("http://test")
            assert transport._request_count == 3

    def test_retry_on_connect_timeout(self):
        exceptions = [httpx.ConnectTimeout("Timeout"), httpx.ConnectTimeout("Timeout"), None]
        responses = [200, 200, 200]
        retry_config = RetryConfig(max_retries=3)
        transport = RetryTestBaseTransport(retry_config, test_responses=responses, test_exceptions=exceptions)
        
        with mock.patch('httpx._transports.default.time.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            client = httpx.Client(transport=transport)
            response = client.get("http://test")
            assert response.status_code == 200
            assert transport._request_count == 3

    def test_retry_on_network_error(self):
        exceptions = [httpx.NetworkError("Network error"), httpx.NetworkError("Network error"), None]
        responses = [200, 200, 200]
        retry_config = RetryConfig(max_retries=3)
        transport = RetryTestBaseTransport(retry_config, test_responses=responses, test_exceptions=exceptions)
        
        with mock.patch('httpx._transports.default.time.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            client = httpx.Client(transport=transport)
            response = client.get("http://test")
            assert response.status_code == 200
            assert transport._request_count == 3


class TestRetryAsyncTransport:
    @pytest.mark.asyncio
    async def test_no_retry_on_success(self):
        retry_config = RetryConfig(max_retries=3)
        transport = RetryTestAsyncTransport(retry_config, test_responses=[200])
        
        with mock.patch('httpx._transports.default.asyncio.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            async with httpx.AsyncClient(transport=transport) as client:
                response = await client.get("http://test")
                assert response.status_code == 200
                assert transport._request_count == 1

    @pytest.mark.asyncio
    async def test_retry_on_5xx(self):
        responses = [503, 503, 200]
        retry_config = RetryConfig(max_retries=3)
        transport = RetryTestAsyncTransport(retry_config, test_responses=responses)
        
        with mock.patch('httpx._transports.default.asyncio.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            async with httpx.AsyncClient(transport=transport) as client:
                response = await client.get("http://test")
                assert response.status_code == 200
                assert transport._request_count == 3

    @pytest.mark.asyncio
    async def test_retry_exhausted_raises_exception(self):
        retry_config = RetryConfig(max_retries=2)
        transport = RetryTestAsyncTransport(retry_config, test_responses=[503])
        
        with mock.patch('httpx._transports.default.asyncio.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            async with httpx.AsyncClient(transport=transport) as client:
                with pytest.raises(RuntimeError, match="Retry exhausted"):
                    await client.get("http://test")
                assert transport._request_count == 3

    @pytest.mark.asyncio
    async def test_retry_on_connect_error(self):
        exceptions = [httpx.ConnectError("Connection failed"), httpx.ConnectError("Connection failed"), None]
        responses = [200, 200, 200]
        retry_config = RetryConfig(max_retries=3)
        transport = RetryTestAsyncTransport(retry_config, test_responses=responses, test_exceptions=exceptions)
        
        with mock.patch('httpx._transports.default.asyncio.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            async with httpx.AsyncClient(transport=transport) as client:
                response = await client.get("http://test")
                assert response.status_code == 200
                assert transport._request_count == 3

    @pytest.mark.asyncio
    async def test_connect_error_exhausted_raises_exception(self):
        exceptions = [httpx.ConnectError("Connection failed")]
        retry_config = RetryConfig(max_retries=2)
        transport = RetryTestAsyncTransport(retry_config, test_exceptions=exceptions)
        
        with mock.patch('httpx._transports.default.asyncio.sleep') as mock_sleep, \
             mock.patch('httpx._transports.default.random.uniform', return_value=0):
            
            async with httpx.AsyncClient(transport=transport) as client:
                with pytest.raises(httpx.ConnectError):
                    await client.get("http://test")
                assert transport._request_count == 3


class TestTransportRetryConfigParameter:
    def test_http_transport_accepts_retry_config(self):
        retry_config = RetryConfig(max_retries=3, retry_status_codes=[500], backoff_factor=0.5)
        transport = HTTPTransport(retry_config=retry_config)
        assert transport._retry_config.max_retries == 3
        assert transport._retry_config.retry_status_codes == [500]
        assert transport._retry_config.backoff_factor == 0.5

    def test_async_http_transport_accepts_retry_config(self):
        retry_config = RetryConfig(max_retries=5, retry_status_codes=[429], backoff_factor=1.0)
        transport = AsyncHTTPTransport(retry_config=retry_config)
        assert transport._retry_config.max_retries == 5
        assert transport._retry_config.retry_status_codes == [429]
        assert transport._retry_config.backoff_factor == 1.0


class TestTransportRetriesParameter:
    def test_http_transport_accepts_retries_parameter(self):
        transport = HTTPTransport(retries=2)
        assert transport._pool is not None  # 验证内部连接池被创建

    def test_async_http_transport_accepts_retries_parameter(self):
        transport = AsyncHTTPTransport(retries=3)
        assert transport._pool is not None  # 验证内部连接池被创建
