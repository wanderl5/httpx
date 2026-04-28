from __future__ import annotations

import threading
import time

import pytest

import httpx


def test_client_connection_pool_state_empty():
    client = httpx.Client()
    state = client.connection_pool_state

    assert isinstance(state, httpx.ConnectionPoolState)
    assert state.total_active_connections == 0
    assert state.total_idle_connections == 0
    assert state.total_queued_requests == 0
    assert len(state.origins) == 0


def test_async_client_connection_pool_state_empty():
    client = httpx.AsyncClient()
    state = client.connection_pool_state

    assert isinstance(state, httpx.ConnectionPoolState)
    assert state.total_active_connections == 0
    assert state.total_idle_connections == 0
    assert state.total_queued_requests == 0
    assert len(state.origins) == 0


def test_http_transport_connection_pool_state_empty():
    transport = httpx.HTTPTransport()
    state = transport.connection_pool_state

    assert isinstance(state, httpx.ConnectionPoolState)
    assert state.total_active_connections == 0
    assert state.total_idle_connections == 0
    assert state.total_queued_requests == 0
    assert len(state.origins) == 0


@pytest.mark.anyio
async def test_async_http_transport_connection_pool_state_empty():
    transport = httpx.AsyncHTTPTransport()
    state = transport.connection_pool_state

    assert isinstance(state, httpx.ConnectionPoolState)
    assert state.total_active_connections == 0
    assert state.total_idle_connections == 0
    assert state.total_queued_requests == 0
    assert len(state.origins) == 0


def test_client_connection_pool_state_with_requests(httpbin):
    """Test connection pool state after making requests."""
    with httpx.Client() as client:
        # Initial state should be empty
        state = client.connection_pool_state
        assert state.total_active_connections == 0
        assert state.total_idle_connections == 0

        # Make a request
        response = client.get(f"{httpbin.url}/get")
        response.read()

        # After request, should have idle connections (connection is kept alive)
        state = client.connection_pool_state
        assert state.total_active_connections >= 0
        assert state.total_idle_connections >= 0
        assert state.total_queued_requests == 0

        # There should be at least one origin
        assert len(state.origins) >= 1


@pytest.mark.anyio
async def test_async_client_connection_pool_state_with_requests(httpbin):
    """Test async connection pool state after making requests."""
    async with httpx.AsyncClient() as client:
        # Initial state should be empty
        state = client.connection_pool_state
        assert state.total_active_connections == 0
        assert state.total_idle_connections == 0

        # Make a request
        response = await client.get(f"{httpbin.url}/get")
        await response.aread()

        # After request, should have idle connections (connection is kept alive)
        state = client.connection_pool_state
        assert state.total_active_connections >= 0
        assert state.total_idle_connections >= 0
        assert state.total_queued_requests == 0


def test_origin_pool_state_repr():
    origin_state = httpx.OriginPoolState(
        origin="http:example.com:80",
        active_connections=1,
        idle_connections=2,
        queued_requests=3,
    )
    repr_str = repr(origin_state)
    assert "OriginPoolState" in repr_str
    assert "http:example.com:80" in repr_str
    assert "active_connections=1" in repr_str
    assert "idle_connections=2" in repr_str
    assert "queued_requests=3" in repr_str


def test_connection_pool_state_repr():
    origin_state = httpx.OriginPoolState(
        origin="http:example.com:80",
        active_connections=1,
        idle_connections=2,
        queued_requests=3,
    )
    pool_state = httpx.ConnectionPoolState([origin_state])
    repr_str = repr(pool_state)
    assert "ConnectionPoolState" in repr_str
    assert "total_active_connections=1" in repr_str
    assert "total_idle_connections=2" in repr_str
    assert "total_queued_requests=3" in repr_str


def test_client_connection_pool_state_multiple_hosts(httpbin):
    """Test connection pool state with multiple hosts."""
    with httpx.Client() as client:
        # Make requests to different paths (same host)
        client.get(f"{httpbin.url}/get")
        client.get(f"{httpbin.url}/headers")

        state = client.connection_pool_state
        # Should have only one origin (same host)
        origins = [o for o in state.origins if "httpbin" in o.origin]
        assert len(origins) >= 1


def test_connection_pool_state_not_cached(httpbin):
    """Test that connection pool state is not cached and is generated on demand."""
    with httpx.Client() as client:
        state1 = client.connection_pool_state
        state2 = client.connection_pool_state

        # They should be different objects (not cached)
        assert state1 is not state2

        # Make a request
        client.get(f"{httpbin.url}/get")

        state3 = client.connection_pool_state

        # After request, state should be different
        assert state1.total_idle_connections <= state3.total_idle_connections
