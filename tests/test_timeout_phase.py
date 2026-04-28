"""
Tests for timeout phase identification feature.

This module tests that timeout exceptions carry phase information
indicating at which stage of the request/response cycle the timeout occurred.
"""
from __future__ import annotations

import pytest

import httpx


def test_timeout_phase_enum():
    """Test that TimeoutPhase enum is properly defined."""
    assert httpx.TimeoutPhase.CONNECT == "connect"
    assert httpx.TimeoutPhase.WRITE == "write"
    assert httpx.TimeoutPhase.READ_HEADERS == "read_headers"
    assert httpx.TimeoutPhase.READ_BODY == "read_body"
    assert httpx.TimeoutPhase.POOL_ACQUISITION == "pool_acquisition"


def test_timeout_exception_phase_property():
    """Test that TimeoutException has phase property."""
    exc = httpx.TimeoutException("Test timeout", phase=httpx.TimeoutPhase.CONNECT)
    assert exc.phase == httpx.TimeoutPhase.CONNECT


def test_timeout_exception_phase_none():
    """Test that TimeoutException can have None phase."""
    exc = httpx.TimeoutException("Test timeout")
    assert exc.phase is None


def test_connect_timeout_default_phase():
    """Test that ConnectTimeout has default phase of CONNECT."""
    exc = httpx.ConnectTimeout("Connection timeout")
    assert exc.phase == httpx.TimeoutPhase.CONNECT


def test_connect_timeout_custom_phase():
    """Test that ConnectTimeout can have custom phase."""
    exc = httpx.ConnectTimeout("Connection timeout", phase=httpx.TimeoutPhase.WRITE)
    assert exc.phase == httpx.TimeoutPhase.WRITE


def test_write_timeout_default_phase():
    """Test that WriteTimeout has default phase of WRITE."""
    exc = httpx.WriteTimeout("Write timeout")
    assert exc.phase == httpx.TimeoutPhase.WRITE


def test_write_timeout_custom_phase():
    """Test that WriteTimeout can have custom phase."""
    exc = httpx.WriteTimeout("Write timeout", phase=httpx.TimeoutPhase.CONNECT)
    assert exc.phase == httpx.TimeoutPhase.CONNECT


def test_read_timeout_no_default_phase():
    """Test that ReadTimeout has no default phase."""
    exc = httpx.ReadTimeout("Read timeout")
    assert exc.phase is None


def test_read_timeout_custom_phase():
    """Test that ReadTimeout can have custom phase."""
    exc = httpx.ReadTimeout("Read timeout", phase=httpx.TimeoutPhase.READ_HEADERS)
    assert exc.phase == httpx.TimeoutPhase.READ_HEADERS


def test_pool_timeout_default_phase():
    """Test that PoolTimeout has default phase of POOL_ACQUISITION."""
    exc = httpx.PoolTimeout("Pool timeout")
    assert exc.phase == httpx.TimeoutPhase.POOL_ACQUISITION


def test_pool_timeout_custom_phase():
    """Test that PoolTimeout can have custom phase."""
    exc = httpx.PoolTimeout("Pool timeout", phase=httpx.TimeoutPhase.CONNECT)
    assert exc.phase == httpx.TimeoutPhase.CONNECT


def test_timeout_exception_with_request():
    """Test that timeout exceptions can have both request and phase."""
    request = httpx.Request("GET", "https://www.example.com")
    exc = httpx.ConnectTimeout(
        "Connection timeout",
        request=request,
        phase=httpx.TimeoutPhase.CONNECT
    )
    assert exc.request == request
    assert exc.phase == httpx.TimeoutPhase.CONNECT


@pytest.mark.anyio
async def test_connect_timeout_phase_in_real_scenario(server):
    """Test that ConnectTimeout has correct phase in real connection timeout."""
    timeout = httpx.Timeout(None, connect=1e-6)
    
    async with httpx.AsyncClient(timeout=timeout) as client:
        with pytest.raises(httpx.ConnectTimeout) as exc_info:
            await client.get("http://10.255.255.1/")
        
        assert exc_info.value.phase == httpx.TimeoutPhase.CONNECT


@pytest.mark.anyio
async def test_write_timeout_phase_in_real_scenario(server):
    """Test that WriteTimeout has correct phase in real write timeout."""
    timeout = httpx.Timeout(None, write=1e-6)
    
    async with httpx.AsyncClient(timeout=timeout) as client:
        with pytest.raises(httpx.WriteTimeout) as exc_info:
            data = b"*" * 1024 * 1024 * 100
            await client.put(server.url.copy_with(path="/slow_response"), content=data)
        
        assert exc_info.value.phase == httpx.TimeoutPhase.WRITE


@pytest.mark.anyio
async def test_read_timeout_phase_headers_in_real_scenario(server):
    """Test that ReadTimeout has READ_HEADERS phase when waiting for response headers."""
    timeout = httpx.Timeout(None, read=1e-6)
    
    async with httpx.AsyncClient(timeout=timeout) as client:
        with pytest.raises(httpx.ReadTimeout) as exc_info:
            await client.get(server.url.copy_with(path="/slow_response"))
        
        assert exc_info.value.phase == httpx.TimeoutPhase.READ_HEADERS


@pytest.mark.anyio
async def test_read_timeout_phase_body_in_real_scenario(server):
    """Test that ReadTimeout has READ_BODY phase when reading response body."""
    timeout = httpx.Timeout(None, read=1e-6)
    
    async with httpx.AsyncClient(timeout=timeout) as client:
        async with client.stream("GET", server.url.copy_with(path="/slow_response")) as response:
            with pytest.raises(httpx.ReadTimeout) as exc_info:
                await response.aread()
            
            assert exc_info.value.phase == httpx.TimeoutPhase.READ_BODY


@pytest.mark.anyio
async def test_pool_timeout_phase_in_real_scenario(server):
    """Test that PoolTimeout has correct phase in real pool timeout."""
    limits = httpx.Limits(max_connections=1)
    timeout = httpx.Timeout(None, pool=1e-4)
    
    async with httpx.AsyncClient(limits=limits, timeout=timeout) as client:
        with pytest.raises(httpx.PoolTimeout) as exc_info:
            async with client.stream("GET", server.url):
                await client.get(server.url)
        
        assert exc_info.value.phase == httpx.TimeoutPhase.POOL_ACQUISITION


def test_sync_connect_timeout_phase(server):
    """Test that ConnectTimeout has correct phase in synchronous client."""
    timeout = httpx.Timeout(None, connect=1e-6)
    
    with httpx.Client(timeout=timeout) as client:
        with pytest.raises(httpx.ConnectTimeout) as exc_info:
            client.get("http://10.255.255.1/")
        
        assert exc_info.value.phase == httpx.TimeoutPhase.CONNECT


def test_sync_write_timeout_phase(server):
    """Test that WriteTimeout has correct phase in synchronous client."""
    timeout = httpx.Timeout(None, write=1e-6)
    
    with httpx.Client(timeout=timeout) as client:
        with pytest.raises(httpx.WriteTimeout) as exc_info:
            data = b"*" * 1024 * 1024 * 100
            client.put(server.url.copy_with(path="/slow_response"), content=data)
        
        assert exc_info.value.phase == httpx.TimeoutPhase.WRITE


def test_sync_read_timeout_phase_headers(server):
    """Test that ReadTimeout has READ_HEADERS phase in synchronous client."""
    timeout = httpx.Timeout(None, read=1e-6)
    
    with httpx.Client(timeout=timeout) as client:
        with pytest.raises(httpx.ReadTimeout) as exc_info:
            client.get(server.url.copy_with(path="/slow_response"))
        
        assert exc_info.value.phase == httpx.TimeoutPhase.READ_HEADERS


def test_sync_read_timeout_phase_body(server):
    """Test that ReadTimeout has READ_BODY phase when reading body in synchronous client."""
    timeout = httpx.Timeout(None, read=1e-6)
    
    with httpx.Client(timeout=timeout) as client:
        with client.stream("GET", server.url.copy_with(path="/slow_response")) as response:
            with pytest.raises(httpx.ReadTimeout) as exc_info:
                response.read()
            
            assert exc_info.value.phase == httpx.TimeoutPhase.READ_BODY


def test_sync_pool_timeout_phase(server):
    """Test that PoolTimeout has correct phase in synchronous client."""
    limits = httpx.Limits(max_connections=1)
    timeout = httpx.Timeout(None, pool=1e-4)
    
    with httpx.Client(limits=limits, timeout=timeout) as client:
        with pytest.raises(httpx.PoolTimeout) as exc_info:
            with client.stream("GET", server.url):
                client.get(server.url)
        
        assert exc_info.value.phase == httpx.TimeoutPhase.POOL_ACQUISITION


def test_timeout_phase_string_representation():
    """Test that TimeoutPhase enum values can be converted to string."""
    assert str(httpx.TimeoutPhase.CONNECT) == "TimeoutPhase.CONNECT"
    assert httpx.TimeoutPhase.CONNECT.value == "connect"


def test_timeout_exception_message_with_phase():
    """Test that timeout exception message is preserved with phase."""
    exc = httpx.ConnectTimeout(
        "Connection timed out after 5.0 seconds",
        phase=httpx.TimeoutPhase.CONNECT
    )
    assert "Connection timed out after 5.0 seconds" in str(exc)
    assert exc.phase == httpx.TimeoutPhase.CONNECT


def test_timeout_phase_comparison():
    """Test that TimeoutPhase enum values can be compared."""
    assert httpx.TimeoutPhase.CONNECT == httpx.TimeoutPhase.CONNECT
    assert httpx.TimeoutPhase.CONNECT != httpx.TimeoutPhase.WRITE
    assert httpx.TimeoutPhase.READ_HEADERS != httpx.TimeoutPhase.READ_BODY


def test_timeout_exception_inheritance():
    """Test that timeout exceptions with phase are still proper exceptions."""
    exc = httpx.ConnectTimeout("Test", phase=httpx.TimeoutPhase.CONNECT)
    assert isinstance(exc, httpx.TimeoutException)
    assert isinstance(exc, httpx.TransportError)
    assert isinstance(exc, httpx.RequestError)
    assert isinstance(exc, httpx.HTTPError)
    assert isinstance(exc, Exception)


def test_catching_timeout_by_base_class_with_phase():
    """Test that timeout exceptions with phase can be caught by base class."""
    exc = httpx.ConnectTimeout("Test", phase=httpx.TimeoutPhase.CONNECT)
    
    caught = False
    try:
        raise exc
    except httpx.TimeoutException as e:
        caught = True
        assert e.phase == httpx.TimeoutPhase.CONNECT
    
    assert caught


def test_multiple_timeout_exceptions_different_phases():
    """Test creating multiple timeout exceptions with different phases."""
    exc1 = httpx.ConnectTimeout("Connect timeout", phase=httpx.TimeoutPhase.CONNECT)
    exc2 = httpx.WriteTimeout("Write timeout", phase=httpx.TimeoutPhase.WRITE)
    exc3 = httpx.ReadTimeout("Read headers timeout", phase=httpx.TimeoutPhase.READ_HEADERS)
    exc4 = httpx.ReadTimeout("Read body timeout", phase=httpx.TimeoutPhase.READ_BODY)
    exc5 = httpx.PoolTimeout("Pool timeout", phase=httpx.TimeoutPhase.POOL_ACQUISITION)
    
    assert exc1.phase == httpx.TimeoutPhase.CONNECT
    assert exc2.phase == httpx.TimeoutPhase.WRITE
    assert exc3.phase == httpx.TimeoutPhase.READ_HEADERS
    assert exc4.phase == httpx.TimeoutPhase.READ_BODY
    assert exc5.phase == httpx.TimeoutPhase.POOL_ACQUISITION
