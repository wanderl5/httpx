from __future__ import annotations

import socket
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
    assert state.total_connections_reused == 0
    assert len(state.origins) == 0


def test_async_client_connection_pool_state_empty():
    client = httpx.AsyncClient()
    state = client.connection_pool_state

    assert isinstance(state, httpx.ConnectionPoolState)
    assert state.total_active_connections == 0
    assert state.total_idle_connections == 0
    assert state.total_queued_requests == 0
    assert state.total_connections_reused == 0
    assert len(state.origins) == 0


def test_http_transport_connection_pool_state_empty():
    transport = httpx.HTTPTransport()
    state = transport.connection_pool_state

    assert isinstance(state, httpx.ConnectionPoolState)
    assert state.total_active_connections == 0
    assert state.total_idle_connections == 0
    assert state.total_queued_requests == 0
    assert state.total_connections_reused == 0
    assert len(state.origins) == 0


@pytest.mark.anyio
async def test_async_http_transport_connection_pool_state_empty():
    transport = httpx.AsyncHTTPTransport()
    state = transport.connection_pool_state

    assert isinstance(state, httpx.ConnectionPoolState)
    assert state.total_active_connections == 0
    assert state.total_idle_connections == 0
    assert state.total_queued_requests == 0
    assert state.total_connections_reused == 0
    assert len(state.origins) == 0


def test_client_connection_pool_state_after_request(httpbin):
    """Test connection pool state after making requests."""
    with httpx.Client() as client:
        state_before = client.connection_pool_state
        assert state_before.total_idle_connections == 0
        assert state_before.total_connections_reused == 0

        response = client.get(f"{httpbin.url}/get")
        response.read()

        state = client.connection_pool_state
        assert state.total_idle_connections == 1
        assert state.total_active_connections == 0
        assert state.total_connections_reused == 0
        assert state.total_queued_requests == 0
        assert len(state.origins) == 1


def test_client_connection_pool_state_connection_reuse(httpbin):
    """Test that connections are reused correctly and reuse count is accurate."""
    with httpx.Client() as client:
        url = f"{httpbin.url}/get"

        response1 = client.get(url)
        response1.read()
        state1 = client.connection_pool_state
        
        assert state1.total_idle_connections == 1
        assert state1.total_active_connections == 0
        assert state1.total_connections_reused == 0

        response2 = client.get(url)
        response2.read()
        state2 = client.connection_pool_state
        
        assert state2.total_idle_connections == 1
        assert state2.total_active_connections == 0
        assert state2.total_connections_reused == 1

        response3 = client.get(url)
        response3.read()
        state3 = client.connection_pool_state
        
        assert state3.total_idle_connections == 1
        assert state3.total_active_connections == 0
        assert state3.total_connections_reused == 2

        assert len(state3.origins) == 1
        origin_state = state3.origins[0]
        assert origin_state.connections_reused == 2


def test_client_connection_pool_state_idle_after_request(httpbin):
    """Test that connection becomes idle after response is fully read."""
    with httpx.Client() as client:
        response = client.get(f"{httpbin.url}/get")
        response.read()

        state = client.connection_pool_state
        assert state.total_idle_connections == 1
        assert state.total_active_connections == 0


def test_client_connection_pool_state_active_during_stream(httpbin):
    """Test that connection is active during streaming response."""
    with httpx.Client() as client:
        with client.stream("GET", f"{httpbin.url}/get") as response:
            state = client.connection_pool_state
            assert state.total_active_connections == 1

        state_after = client.connection_pool_state
        assert state_after.total_idle_connections == 1
        assert state_after.total_active_connections == 0


def test_origin_pool_state_repr():
    origin_state = httpx.OriginPoolState(
        origin="http://example.com:80",
        active_connections=1,
        idle_connections=2,
        queued_requests=3,
        connections_reused=10,
    )
    repr_str = repr(origin_state)
    assert "OriginPoolState" in repr_str
    assert "http://example.com:80" in repr_str
    assert "active_connections=1" in repr_str
    assert "idle_connections=2" in repr_str
    assert "queued_requests=3" in repr_str
    assert "connections_reused=10" in repr_str


def test_connection_pool_state_repr():
    origin_state = httpx.OriginPoolState(
        origin="http://example.com:80",
        active_connections=1,
        idle_connections=2,
        queued_requests=3,
        connections_reused=10,
    )
    pool_state = httpx.ConnectionPoolState([origin_state])
    repr_str = repr(pool_state)
    assert "ConnectionPoolState" in repr_str
    assert "total_active_connections=1" in repr_str
    assert "total_idle_connections=2" in repr_str
    assert "total_queued_requests=3" in repr_str
    assert "total_connections_reused=10" in repr_str


def test_client_connection_pool_state_multiple_origins():
    """Test connection pool state with connections to multiple different hosts."""
    server1 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server1.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server1.bind(('127.0.0.1', 0))
    server1.listen(5)
    host1, port1 = server1.getsockname()

    server2 = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server2.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server2.bind(('127.0.0.1', 0))
    server2.listen(5)
    host2, port2 = server2.getsockname()

    def server_thread(server):
        while True:
            try:
                conn, addr = server.accept()
                data = conn.recv(1024)
                if data:
                    response = b'HTTP/1.1 200 OK\r\nContent-Length: 0\r\nConnection: keep-alive\r\n\r\n'
                    conn.sendall(response)
                    time.sleep(0.5)
                conn.close()
            except:
                break

    t1 = threading.Thread(target=server_thread, args=(server1,))
    t1.daemon = True
    t1.start()

    t2 = threading.Thread(target=server_thread, args=(server2,))
    t2.daemon = True
    t2.start()

    with httpx.Client() as client:
        client.get(f"http://{host1}:{port1}/")
        client.get(f"http://{host2}:{port2}/")

        state = client.connection_pool_state
        assert len(state.origins) == 2

        origins_by_port = {}
        for origin_state in state.origins:
            port = int(origin_state.origin.split(":")[-1])
            origins_by_port[port] = origin_state

        assert port1 in origins_by_port
        assert port2 in origins_by_port
        assert origins_by_port[port1].connections_reused == 0
        assert origins_by_port[port2].connections_reused == 0

    server1.close()
    server2.close()


def test_connection_pool_state_not_cached(httpbin):
    """Test that connection pool state is not cached and is generated on demand."""
    with httpx.Client() as client:
        state1 = client.connection_pool_state
        state2 = client.connection_pool_state
        assert state1 is not state2

        client.get(f"{httpbin.url}/get")
        state3 = client.connection_pool_state
        assert state1.total_idle_connections < state3.total_idle_connections


def test_connection_pool_state_pool_exhaustion():
    """Test queued requests when pool is exhausted."""
    server = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    server.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    server.bind(('127.0.0.1', 0))
    server.listen(5)
    host, port = server.getsockname()

    active_conns = []
    
    def server_thread(server):
        while True:
            try:
                conn, addr = server.accept()
                active_conns.append(conn)
                data = conn.recv(1024)
                if data:
                    response = b'HTTP/1.1 200 OK\r\nTransfer-Encoding: chunked\r\nConnection: keep-alive\r\n\r\n'
                    conn.sendall(response)
            except:
                for c in active_conns:
                    try:
                        c.close()
                    except:
                        pass
                break

    t = threading.Thread(target=server_thread, args=(server,))
    t.daemon = True
    t.start()

    limits = httpx.Limits(max_connections=1, max_keepalive_connections=1)
    with httpx.Client(limits=limits) as client:
        url = f"http://{host}:{port}/"

        responses = []
        
        def make_request_and_hold(index):
            try:
                with client.stream("GET", url) as response:
                    responses.append(response)
                    time.sleep(1.0)
            except Exception:
                pass

        threads = [threading.Thread(target=make_request_and_hold, args=(i,)) for i in range(3)]
        for t in threads:
            t.start()

        time.sleep(0.3)

        state = client.connection_pool_state
        assert state.total_queued_requests >= 1, f"Expected queued_requests >= 1, got {state.total_queued_requests}"

        for t in threads:
            t.join(timeout=2.0)

    server.close()


@pytest.mark.anyio
async def test_async_client_connection_pool_state_connection_reuse(httpbin):
    """Test async connection reuse count is accurate."""
    async with httpx.AsyncClient() as client:
        url = f"{httpbin.url}/get"

        await (await client.get(url)).aread()
        state1 = client.connection_pool_state
        assert state1.total_connections_reused == 0

        await (await client.get(url)).aread()
        state2 = client.connection_pool_state
        assert state2.total_connections_reused == 1

        await (await client.get(url)).aread()
        state3 = client.connection_pool_state
        assert state3.total_connections_reused == 2


def test_connection_pool_state_snapshot_is_fresh(httpbin):
    """Test that each call generates a fresh snapshot."""
    with httpx.Client() as client:
        client.get(f"{httpbin.url}/get")

        state1 = client.connection_pool_state
        state2 = client.connection_pool_state

        assert state1 is not state2
        assert state1.origins is not state2.origins
        assert state1.origins[0] is not state2.origins[0]


def test_client_connection_pool_state_origin_details(httpbin):
    """Test that origin details are correctly populated."""
    with httpx.Client() as client:
        response = client.get(f"{httpbin.url}/get")
        response.read()

        state = client.connection_pool_state
        assert len(state.origins) == 1

        origin_state = state.origins[0]
        assert "httpbin" in origin_state.origin or "127.0.0.1" in origin_state.origin
        assert origin_state.active_connections == 0
        assert origin_state.idle_connections == 1
        assert origin_state.queued_requests == 0
        assert origin_state.connections_reused == 0


def test_client_connection_pool_state_connection_reuse_with_multiple_requests(httpbin):
    """Test connection reuse with 5 requests - should reuse 4 times."""
    with httpx.Client() as client:
        url = f"{httpbin.url}/get"

        for i in range(5):
            response = client.get(url)
            response.read()

        state = client.connection_pool_state
        
        assert state.total_idle_connections == 1
        assert state.total_connections_reused == 4
        assert len(state.origins) == 1
        assert state.origins[0].connections_reused == 4


def test_connection_pool_state_thread_safe_access(httpbin):
    """Test thread-safe access to connection pool state."""
    with httpx.Client() as client:
        results = []
        
        def check_state():
            for _ in range(10):
                state = client.connection_pool_state
                results.append((state.total_active_connections, state.total_idle_connections))
                time.sleep(0.01)

        threads = [threading.Thread(target=check_state) for _ in range(5)]
        for t in threads:
            t.start()
        
        client.get(f"{httpbin.url}/get").read()
        
        for t in threads:
            t.join()

        assert len(results) == 50
        for active, idle in results:
            assert active >= 0
            assert idle >= 0
