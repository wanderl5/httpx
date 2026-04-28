"""
Tests for timeout phase identification feature.

This module tests that timeout exceptions carry phase information
indicating at which stage of the request/response cycle a timeout occurred.

Tests use mocked httpcore exceptions to ensure stable coverage of
exception mapping behavior without depending on real network behavior.
"""
from __future__ import annotations

from unittest.mock import MagicMock, patch

import pytest

import httpx
from httpx._exceptions import TimeoutPhase


class TestTimeoutPhaseEnum:
    """Test TimeoutPhase enum definition."""

    def test_connect_phase_value(self) -> None:
        assert TimeoutPhase.CONNECT.value == "connect"

    def test_write_phase_value(self) -> None:
        assert TimeoutPhase.WRITE.value == "write"

    def test_read_headers_phase_value(self) -> None:
        assert TimeoutPhase.READ_HEADERS.value == "read_headers"

    def test_read_body_phase_value(self) -> None:
        assert TimeoutPhase.READ_BODY.value == "read_body"

    def test_phase_is_string_enum(self) -> None:
        assert isinstance(TimeoutPhase.CONNECT, str)
        assert TimeoutPhase.CONNECT == "connect"


class TestTimeoutExceptionPhase:
    """Test that TimeoutException and subclasses handle phase correctly."""

    def test_timeout_exception_accepts_phase(self) -> None:
        exc = httpx.TimeoutException("Test", phase=TimeoutPhase.CONNECT)
        assert exc.phase == TimeoutPhase.CONNECT

    def test_timeout_exception_phase_none_by_default(self) -> None:
        exc = httpx.TimeoutException("Test")
        assert exc.phase is None

    def test_connect_timeout_default_phase(self) -> None:
        exc = httpx.ConnectTimeout("Test")
        assert exc.phase == TimeoutPhase.CONNECT

    def test_connect_timeout_can_override_phase(self) -> None:
        exc = httpx.ConnectTimeout("Test", phase=TimeoutPhase.WRITE)
        assert exc.phase == TimeoutPhase.WRITE

    def test_write_timeout_default_phase(self) -> None:
        exc = httpx.WriteTimeout("Test")
        assert exc.phase == TimeoutPhase.WRITE

    def test_write_timeout_can_override_phase(self) -> None:
        exc = httpx.WriteTimeout("Test", phase=TimeoutPhase.CONNECT)
        assert exc.phase == TimeoutPhase.CONNECT

    def test_read_timeout_no_default_phase(self) -> None:
        exc = httpx.ReadTimeout("Test")
        assert exc.phase is None

    def test_read_timeout_accepts_custom_phase(self) -> None:
        exc = httpx.ReadTimeout("Test", phase=TimeoutPhase.READ_BODY)
        assert exc.phase == TimeoutPhase.READ_BODY

    def test_pool_timeout_no_default_phase(self) -> None:
        exc = httpx.PoolTimeout("Test")
        assert exc.phase is None

    def test_pool_timeout_accepts_custom_phase(self) -> None:
        exc = httpx.PoolTimeout("Test", phase=TimeoutPhase.CONNECT)
        assert exc.phase == TimeoutPhase.CONNECT

    def test_timeout_exception_with_request_and_phase(self) -> None:
        request = httpx.Request("GET", "https://example.com")
        exc = httpx.ConnectTimeout(
            "Test",
            request=request,
            phase=TimeoutPhase.CONNECT
        )
        assert exc.request is request
        assert exc.phase == TimeoutPhase.CONNECT

    def test_timeout_exception_inheritance(self) -> None:
        exc = httpx.ConnectTimeout("Test", phase=TimeoutPhase.CONNECT)
        assert isinstance(exc, httpx.TimeoutException)
        assert isinstance(exc, httpx.TransportError)
        assert isinstance(exc, httpx.RequestError)
        assert isinstance(exc, Exception)


class TestMapHttpcoreExceptions:
    """Test that map_httpcore_exceptions correctly maps httpcore exceptions with phases."""

    def test_connect_timeout_mapping(self) -> None:
        import httpcore
        from httpx._transports.default import map_httpcore_exceptions

        with pytest.raises(httpx.ConnectTimeout) as exc_info:
            with map_httpcore_exceptions():
                raise httpcore.ConnectTimeout("Connection timed out")
        assert exc_info.value.phase == TimeoutPhase.CONNECT
        assert "Connection timed out" in str(exc_info.value)

    def test_write_timeout_mapping(self) -> None:
        import httpcore
        from httpx._transports.default import map_httpcore_exceptions

        with pytest.raises(httpx.WriteTimeout) as exc_info:
            with map_httpcore_exceptions():
                raise httpcore.WriteTimeout("Write timed out")
        assert exc_info.value.phase == TimeoutPhase.WRITE
        assert "Write timed out" in str(exc_info.value)

    def test_pool_timeout_mapping(self) -> None:
        import httpcore
        from httpx._transports.default import map_httpcore_exceptions

        with pytest.raises(httpx.PoolTimeout) as exc_info:
            with map_httpcore_exceptions():
                raise httpcore.PoolTimeout("Pool timed out")
        assert exc_info.value.phase is None
        assert "Pool timed out" in str(exc_info.value)

    def test_read_timeout_without_phase_uses_none(self) -> None:
        import httpcore
        from httpx._transports.default import map_httpcore_exceptions

        with pytest.raises(httpx.ReadTimeout) as exc_info:
            with map_httpcore_exceptions():
                raise httpcore.ReadTimeout("Read timed out")
        assert exc_info.value.phase is None
        assert "Read timed out" in str(exc_info.value)

    def test_read_timeout_with_read_headers_phase(self) -> None:
        import httpcore
        from httpx._transports.default import map_httpcore_exceptions

        with pytest.raises(httpx.ReadTimeout) as exc_info:
            with map_httpcore_exceptions(phase=TimeoutPhase.READ_HEADERS):
                raise httpcore.ReadTimeout("Read timed out")
        assert exc_info.value.phase == TimeoutPhase.READ_HEADERS

    def test_read_timeout_with_read_body_phase(self) -> None:
        import httpcore
        from httpx._transports.default import map_httpcore_exceptions

        with pytest.raises(httpx.ReadTimeout) as exc_info:
            with map_httpcore_exceptions(phase=TimeoutPhase.READ_BODY):
                raise httpcore.ReadTimeout("Read timed out")
        assert exc_info.value.phase == TimeoutPhase.READ_BODY

    def test_generic_timeout_exception_mapping(self) -> None:
        import httpcore
        from httpx._transports.default import map_httpcore_exceptions

        with pytest.raises(httpx.TimeoutException) as exc_info:
            with map_httpcore_exceptions():
                raise httpcore.TimeoutException("Generic timeout")
        assert exc_info.value.phase is None

    def test_exception_chaining_preserved(self) -> None:
        import httpcore
        from httpx._transports.default import map_httpcore_exceptions

        with pytest.raises(httpx.ConnectTimeout) as exc_info:
            with map_httpcore_exceptions():
                raise httpcore.ConnectTimeout("Original error")
        assert exc_info.value.__cause__ is not None
        assert isinstance(exc_info.value.__cause__, httpcore.ConnectTimeout)


class TestResponseStreamPhase:
    """Test that ResponseStream iteration sets correct phase."""

    def test_sync_response_stream_read_timeout_has_read_body_phase(self) -> None:
        import httpcore
        from httpx._transports.default import ResponseStream

        class FailingIterable:
            def __iter__(self):
                raise httpcore.ReadTimeout("timeout")

            def close(self):
                pass

        stream = ResponseStream(FailingIterable())
        with pytest.raises(httpx.ReadTimeout) as exc_info:
            for _ in stream:
                pass

        assert exc_info.value.phase == TimeoutPhase.READ_BODY


class TestHandleRequestPhaseMapping:
    """Test handle_request correctly maps exceptions with phases."""

    def test_handle_request_connect_timeout_has_connect_phase(self) -> None:
        import httpcore
        from httpx._transports.default import HTTPTransport

        transport = HTTPTransport()
        transport._pool = MagicMock()
        transport._pool.handle_request = MagicMock(
            side_effect=httpcore.ConnectTimeout("Connection failed")
        )

        request = httpx.Request("GET", "https://example.com")

        with pytest.raises(httpx.ConnectTimeout) as exc_info:
            transport.handle_request(request)

        assert exc_info.value.phase == TimeoutPhase.CONNECT

    def test_handle_request_write_timeout_has_write_phase(self) -> None:
        import httpcore
        from httpx._transports.default import HTTPTransport

        transport = HTTPTransport()
        transport._pool = MagicMock()
        transport._pool.handle_request = MagicMock(
            side_effect=httpcore.WriteTimeout("Write failed")
        )

        request = httpx.Request("GET", "https://example.com")

        with pytest.raises(httpx.WriteTimeout) as exc_info:
            transport.handle_request(request)

        assert exc_info.value.phase == TimeoutPhase.WRITE

    def test_handle_request_pool_timeout_has_none_phase(self) -> None:
        import httpcore
        from httpx._transports.default import HTTPTransport

        transport = HTTPTransport()
        transport._pool = MagicMock()
        transport._pool.handle_request = MagicMock(
            side_effect=httpcore.PoolTimeout("Pool timeout")
        )

        request = httpx.Request("GET", "https://example.com")

        with pytest.raises(httpx.PoolTimeout) as exc_info:
            transport.handle_request(request)

        assert exc_info.value.phase is None

    def test_handle_request_read_timeout_has_read_headers_phase(self) -> None:
        import httpcore
        from httpx._transports.default import HTTPTransport

        transport = HTTPTransport()
        transport._pool = MagicMock()
        transport._pool.handle_request = MagicMock(
            side_effect=httpcore.ReadTimeout("Read failed")
        )

        request = httpx.Request("GET", "https://example.com")

        with pytest.raises(httpx.ReadTimeout) as exc_info:
            transport.handle_request(request)

        assert exc_info.value.phase == TimeoutPhase.READ_HEADERS

    def test_handle_request_generic_timeout_has_none_phase(self) -> None:
        import httpcore
        from httpx._transports.default import HTTPTransport

        transport = HTTPTransport()
        transport._pool = MagicMock()
        transport._pool.handle_request = MagicMock(
            side_effect=httpcore.TimeoutException("Timeout")
        )

        request = httpx.Request("GET", "https://example.com")

        with pytest.raises(httpx.TimeoutException) as exc_info:
            transport.handle_request(request)

        assert exc_info.value.phase is None


class TestHandleAsyncRequestPhaseMapping:
    """Test handle_async_request correctly maps exceptions with phases."""

    @pytest.mark.anyio
    async def test_handle_async_request_connect_timeout_has_connect_phase(self) -> None:
        import httpcore
        from httpx._transports.default import AsyncHTTPTransport

        transport = AsyncHTTPTransport()
        transport._pool = MagicMock()
        transport._pool.handle_async_request = MagicMock(
            side_effect=httpcore.ConnectTimeout("Connection failed")
        )

        request = httpx.Request("GET", "https://example.com")

        with pytest.raises(httpx.ConnectTimeout) as exc_info:
            await transport.handle_async_request(request)

        assert exc_info.value.phase == TimeoutPhase.CONNECT

    @pytest.mark.anyio
    async def test_handle_async_request_write_timeout_has_write_phase(self) -> None:
        import httpcore
        from httpx._transports.default import AsyncHTTPTransport

        transport = AsyncHTTPTransport()
        transport._pool = MagicMock()
        transport._pool.handle_async_request = MagicMock(
            side_effect=httpcore.WriteTimeout("Write failed")
        )

        request = httpx.Request("GET", "https://example.com")

        with pytest.raises(httpx.WriteTimeout) as exc_info:
            await transport.handle_async_request(request)

        assert exc_info.value.phase == TimeoutPhase.WRITE

    @pytest.mark.anyio
    async def test_handle_async_request_read_timeout_has_read_headers_phase(self) -> None:
        import httpcore
        from httpx._transports.default import AsyncHTTPTransport

        transport = AsyncHTTPTransport()
        transport._pool = MagicMock()
        transport._pool.handle_async_request = MagicMock(
            side_effect=httpcore.ReadTimeout("Read failed")
        )

        request = httpx.Request("GET", "https://example.com")

        with pytest.raises(httpx.ReadTimeout) as exc_info:
            await transport.handle_async_request(request)

        assert exc_info.value.phase == TimeoutPhase.READ_HEADERS

    @pytest.mark.anyio
    async def test_handle_async_request_pool_timeout_has_none_phase(self) -> None:
        import httpcore
        from httpx._transports.default import AsyncHTTPTransport

        transport = AsyncHTTPTransport()
        transport._pool = MagicMock()
        transport._pool.handle_async_request = MagicMock(
            side_effect=httpcore.PoolTimeout("Pool timeout")
        )

        request = httpx.Request("GET", "https://example.com")

        with pytest.raises(httpx.PoolTimeout) as exc_info:
            await transport.handle_async_request(request)

        assert exc_info.value.phase is None


class TestPublicAPI:
    """Test that TimeoutPhase is properly exported in public API."""

    def test_timeout_phase_in_httpx_module(self) -> None:
        assert hasattr(httpx, "TimeoutPhase")
        assert httpx.TimeoutPhase.CONNECT == "connect"
        assert httpx.TimeoutPhase.WRITE == "write"
        assert httpx.TimeoutPhase.READ_HEADERS == "read_headers"
        assert httpx.TimeoutPhase.READ_BODY == "read_body"

    def test_timeout_phase_not_in_all_without_pool_acquisition(self) -> None:
        assert "POOL_ACQUISITION" not in dir(TimeoutPhase)


class TestErrorHandling:
    """Test error handling scenarios with phase information."""

    def test_catching_by_base_class_preserves_phase(self) -> None:
        exc = httpx.ConnectTimeout("Test", phase=TimeoutPhase.CONNECT)

        caught_exc = None
        try:
            raise exc
        except httpx.TimeoutException as e:
            caught_exc = e

        assert caught_exc is not None
        assert caught_exc.phase == TimeoutPhase.CONNECT
        assert isinstance(caught_exc, httpx.ConnectTimeout)

    def test_multiple_different_timeout_types_with_phases(self) -> None:
        exc1 = httpx.ConnectTimeout("T1", phase=httpx.TimeoutPhase.CONNECT)
        exc2 = httpx.WriteTimeout("T2", phase=httpx.TimeoutPhase.WRITE)
        exc3 = httpx.ReadTimeout("T3", phase=httpx.TimeoutPhase.READ_HEADERS)
        exc4 = httpx.ReadTimeout("T4", phase=httpx.TimeoutPhase.READ_BODY)

        assert exc1.phase == httpx.TimeoutPhase.CONNECT
        assert exc2.phase == httpx.TimeoutPhase.WRITE
        assert exc3.phase == httpx.TimeoutPhase.READ_HEADERS
        assert exc4.phase == httpx.TimeoutPhase.READ_BODY

    def test_phase_value_accessible_for_logging(self) -> None:
        exc = httpx.ReadTimeout("Timeout", phase=TimeoutPhase.READ_BODY)
        assert exc.phase.value == "read_body"

    def test_phase_comparison(self) -> None:
        assert TimeoutPhase.CONNECT == TimeoutPhase.CONNECT
        assert TimeoutPhase.CONNECT != TimeoutPhase.WRITE
        assert TimeoutPhase.READ_HEADERS != TimeoutPhase.READ_BODY
