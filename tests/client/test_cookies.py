import asyncio
import os
import tempfile
from http.cookiejar import Cookie, CookieJar

import pytest

import httpx


def get_and_set_cookies(request: httpx.Request) -> httpx.Response:
    if request.url.path == "/echo_cookies":
        data = {"cookies": request.headers.get("cookie")}
        return httpx.Response(200, json=data)
    elif request.url.path == "/set_cookie":
        return httpx.Response(200, headers={"set-cookie": "example-name=example-value"})
    else:
        raise NotImplementedError()  # pragma: no cover


def test_set_cookie() -> None:
    """
    Send a request including a cookie.
    """
    url = "http://example.org/echo_cookies"
    cookies = {"example-name": "example-value"}

    client = httpx.Client(
        cookies=cookies, transport=httpx.MockTransport(get_and_set_cookies)
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.json() == {"cookies": "example-name=example-value"}


def test_set_per_request_cookie_is_deprecated() -> None:
    """
    Sending a request including a per-request cookie is deprecated.
    """
    url = "http://example.org/echo_cookies"
    cookies = {"example-name": "example-value"}

    client = httpx.Client(transport=httpx.MockTransport(get_and_set_cookies))
    with pytest.warns(DeprecationWarning):
        response = client.get(url, cookies=cookies)

    assert response.status_code == 200
    assert response.json() == {"cookies": "example-name=example-value"}


def test_set_cookie_with_cookiejar() -> None:
    """
    Send a request including a cookie, using a `CookieJar` instance.
    """

    url = "http://example.org/echo_cookies"
    cookies = CookieJar()
    cookie = Cookie(
        version=0,
        name="example-name",
        value="example-value",
        port=None,
        port_specified=False,
        domain="",
        domain_specified=False,
        domain_initial_dot=False,
        path="/",
        path_specified=True,
        secure=False,
        expires=None,
        discard=True,
        comment=None,
        comment_url=None,
        rest={"HttpOnly": ""},
        rfc2109=False,
    )
    cookies.set_cookie(cookie)

    client = httpx.Client(
        cookies=cookies, transport=httpx.MockTransport(get_and_set_cookies)
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.json() == {"cookies": "example-name=example-value"}


def test_setting_client_cookies_to_cookiejar() -> None:
    """
    Send a request including a cookie, using a `CookieJar` instance.
    """

    url = "http://example.org/echo_cookies"
    cookies = CookieJar()
    cookie = Cookie(
        version=0,
        name="example-name",
        value="example-value",
        port=None,
        port_specified=False,
        domain="",
        domain_specified=False,
        domain_initial_dot=False,
        path="/",
        path_specified=True,
        secure=False,
        expires=None,
        discard=True,
        comment=None,
        comment_url=None,
        rest={"HttpOnly": ""},
        rfc2109=False,
    )
    cookies.set_cookie(cookie)

    client = httpx.Client(
        cookies=cookies, transport=httpx.MockTransport(get_and_set_cookies)
    )
    response = client.get(url)

    assert response.status_code == 200
    assert response.json() == {"cookies": "example-name=example-value"}


def test_set_cookie_with_cookies_model() -> None:
    """
    Send a request including a cookie, using a `Cookies` instance.
    """

    url = "http://example.org/echo_cookies"
    cookies = httpx.Cookies()
    cookies["example-name"] = "example-value"

    client = httpx.Client(transport=httpx.MockTransport(get_and_set_cookies))
    client.cookies = cookies
    response = client.get(url)

    assert response.status_code == 200
    assert response.json() == {"cookies": "example-name=example-value"}


def test_get_cookie() -> None:
    url = "http://example.org/set_cookie"

    client = httpx.Client(transport=httpx.MockTransport(get_and_set_cookies))
    response = client.get(url)

    assert response.status_code == 200
    assert response.cookies["example-name"] == "example-value"
    assert client.cookies["example-name"] == "example-value"


def test_cookie_persistence() -> None:
    """
    Ensure that Client instances persist cookies between requests.
    """
    client = httpx.Client(transport=httpx.MockTransport(get_and_set_cookies))

    response = client.get("http://example.org/echo_cookies")
    assert response.status_code == 200
    assert response.json() == {"cookies": None}

    response = client.get("http://example.org/set_cookie")
    assert response.status_code == 200
    assert response.cookies["example-name"] == "example-value"
    assert client.cookies["example-name"] == "example-value"

    response = client.get("http://example.org/echo_cookies")
    assert response.status_code == 200
    assert response.json() == {"cookies": "example-name=example-value"}


def test_cookie_file_persistence() -> None:
    """
    Test that cookies are saved to and loaded from a file.
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        cookie_file = os.path.join(temp_dir, "cookies.txt")
        
        client = httpx.Client(
            transport=httpx.MockTransport(get_and_set_cookies),
            cookie_file=cookie_file
        )
        
        response = client.get("http://example.org/set_cookie")
        assert response.status_code == 200
        assert client.cookies["example-name"] == "example-value"
        
        client.close()
        
        assert os.path.exists(cookie_file)
        
        new_client = httpx.Client(
            transport=httpx.MockTransport(get_and_set_cookies),
            cookie_file=cookie_file
        )
        
        assert new_client.cookies["example-name"] == "example-value"
        
        response = new_client.get("http://example.org/echo_cookies")
        assert response.status_code == 200
        assert response.json() == {"cookies": "example-name=example-value"}
        
        new_client.close()


def test_cookie_file_context_manager() -> None:
    """
    Test that cookies are saved when using context manager.
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        cookie_file = os.path.join(temp_dir, "cookies.txt")
        
        with httpx.Client(
            transport=httpx.MockTransport(get_and_set_cookies),
            cookie_file=cookie_file
        ) as client:
            response = client.get("http://example.org/set_cookie")
            assert response.status_code == 200
        
        assert os.path.exists(cookie_file)
        
        with httpx.Client(
            transport=httpx.MockTransport(get_and_set_cookies),
            cookie_file=cookie_file
        ) as client:
            assert client.cookies["example-name"] == "example-value"


def test_cookies_class_save_load() -> None:
    """
    Test the Cookies class save and load methods directly.
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        cookie_file = os.path.join(temp_dir, "cookies.txt")
        
        cookies = httpx.Cookies(cookie_file=cookie_file)
        cookies.set("test-name", "test-value", domain="example.com")
        
        cookies.save()
        
        assert os.path.exists(cookie_file)
        
        new_cookies = httpx.Cookies(cookie_file=cookie_file)
        
        assert new_cookies.get("test-name", domain="example.com") == "test-value"


def test_cookies_class_no_file() -> None:
    """
    Test that save and load do nothing when no cookie_file is provided.
    """
    cookies = httpx.Cookies()
    cookies.set("test-name", "test-value")
    
    cookies.save()
    cookies.load()
    
    assert cookies["test-name"] == "test-value"


@pytest.mark.asyncio
async def test_async_client_cookie_file_persistence() -> None:
    """
    Test that AsyncClient saves and loads cookies from a file.
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        cookie_file = os.path.join(temp_dir, "cookies.txt")
        
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(get_and_set_cookies),
            cookie_file=cookie_file
        ) as client:
            response = await client.get("http://example.org/set_cookie")
            assert response.status_code == 200
        
        assert os.path.exists(cookie_file)
        
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(get_and_set_cookies),
            cookie_file=cookie_file
        ) as client:
            assert client.cookies["example-name"] == "example-value"
            
            response = await client.get("http://example.org/echo_cookies")
            assert response.status_code == 200
            assert response.json() == {"cookies": "example-name=example-value"}


def test_cookie_file_atomic_write() -> None:
    """
    Test that cookie file writes are atomic.
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        cookie_file = os.path.join(temp_dir, "cookies.txt")
        
        initial_cookies = httpx.Cookies(cookie_file=cookie_file)
        initial_cookies.set("old-cookie", "old-value", domain="example.com")
        initial_cookies.save()
        
        cookies = httpx.Cookies(cookie_file=cookie_file)
        cookies.set("new-cookie", "new-value", domain="example.com")
        
        original_save = cookies.jar.save
        
        def failing_save(filename, *args, **kwargs):
            raise IOError("Simulated write failure")
        
        cookies.jar.save = failing_save
        
        try:
            cookies.save()
        except IOError:
            pass
        
        with open(cookie_file, "r") as f:
            content = f.read()
        
        assert "old-cookie" in content
        assert "new-cookie" not in content
        
        cookies.jar.save = original_save
        cookies.save()
        
        with open(cookie_file, "r") as f:
            content = f.read()
        
        assert "old-cookie" in content
        assert "new-cookie" in content


def test_cookie_file_saved_immediately_after_request() -> None:
    """
    Test that cookies are saved to file immediately after receiving Set-Cookie,
    before the client is closed.
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        cookie_file = os.path.join(temp_dir, "cookies.txt")
        
        client = httpx.Client(
            transport=httpx.MockTransport(get_and_set_cookies),
            cookie_file=cookie_file
        )
        
        assert not os.path.exists(cookie_file), "Cookie file should not exist before first request"
        
        response = client.get("http://example.org/set_cookie")
        assert response.status_code == 200
        assert client.cookies["example-name"] == "example-value"
        
        assert os.path.exists(cookie_file), "Cookie file should exist immediately after request"
        
        with open(cookie_file, "r") as f:
            content = f.read()
        
        assert "example-name" in content, "Cookie should be in file before client close"
        assert "example-value" in content
        
        new_client = httpx.Client(
            transport=httpx.MockTransport(get_and_set_cookies),
            cookie_file=cookie_file
        )
        
        assert new_client.cookies["example-name"] == "example-value", \
            "New client should load cookie before original client closes"
        
        new_client.close()
        client.close()


@pytest.mark.asyncio
async def test_async_client_cookie_file_saved_immediately_after_request() -> None:
    """
    Test that AsyncClient saves cookies to file immediately after receiving Set-Cookie,
    before the client is closed.
    """
    with tempfile.TemporaryDirectory() as temp_dir:
        cookie_file = os.path.join(temp_dir, "cookies.txt")
        
        async with httpx.AsyncClient(
            transport=httpx.MockTransport(get_and_set_cookies),
            cookie_file=cookie_file
        ) as client:
            assert not os.path.exists(cookie_file), "Cookie file should not exist before first request"
            
            response = await client.get("http://example.org/set_cookie")
            assert response.status_code == 200
            assert client.cookies["example-name"] == "example-value"
            
            assert os.path.exists(cookie_file), "Cookie file should exist immediately after request"
            
            with open(cookie_file, "r") as f:
                content = f.read()
            
            assert "example-name" in content, "Cookie should be in file before client close"
            assert "example-value" in content


def test_cookie_file_atomic_write_in_request_path() -> None:
    """
    Test that atomic write works in the client request path.
    Simulates a save failure during request processing to ensure
    the original cookie file is not corrupted.
    """
    def handler_with_multiple_cookies(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/set_cookie":
            return httpx.Response(200, headers={"set-cookie": "example-name=example-value"})
        elif request.url.path == "/set_new_cookie":
            return httpx.Response(200, headers={"set-cookie": "new-cookie=new-value"})
        elif request.url.path == "/echo_cookies":
            data = {"cookies": request.headers.get("cookie")}
            return httpx.Response(200, json=data)
        raise NotImplementedError()
    
    with tempfile.TemporaryDirectory() as temp_dir:
        cookie_file = os.path.join(temp_dir, "cookies.txt")
        
        initial_client = httpx.Client(
            transport=httpx.MockTransport(handler_with_multiple_cookies),
            cookie_file=cookie_file
        )
        initial_client.get("http://example.org/set_cookie")
        initial_client.close()
        
        with open(cookie_file, "r") as f:
            original_content = f.read()
        
        assert "example-name" in original_content
        assert "example-value" in original_content
        
        client = httpx.Client(
            transport=httpx.MockTransport(handler_with_multiple_cookies),
            cookie_file=cookie_file
        )
        
        original_save = client.cookies.jar.save
        
        def failing_save(filename, *args, **kwargs):
            raise IOError("Simulated disk write failure")
        
        client.cookies.jar.save = failing_save
        
        try:
            response = client.get("http://example.org/set_new_cookie")
            assert False, "Should have raised IOError"
        except IOError:
            pass
        
        with open(cookie_file, "r") as f:
            content_after_failure = f.read()
        
        assert content_after_failure == original_content, \
            "Original cookie file should not be corrupted after save failure"
        
        assert "example-name" in content_after_failure
        assert "example-value" in content_after_failure
        assert "new-cookie" not in content_after_failure
        
        client.cookies.jar.save = original_save
        client.close()
