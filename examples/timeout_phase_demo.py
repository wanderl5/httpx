"""
Demonstration of timeout phase identification feature.

This script shows how to use the timeout phase feature to identify
at which stage of the request/response cycle a timeout occurred.
"""
import httpx


def example_usage():
    """Example of how to use timeout phase in error handling."""
    
    # Example 1: Catching timeout and checking phase
    print("Example 1: Basic timeout phase checking")
    print("-" * 50)
    
    try:
        # Simulate a timeout exception
        raise httpx.ConnectTimeout(
            "Connection timed out after 5.0 seconds",
            phase=httpx.TimeoutPhase.CONNECT
        )
    except httpx.TimeoutException as exc:
        print(f"Timeout occurred: {exc}")
        print(f"Phase: {exc.phase}")
        print(f"Phase value: {exc.phase.value if exc.phase else 'Unknown'}")
        
        # You can now handle different phases differently
        if exc.phase == httpx.TimeoutPhase.CONNECT:
            print("→ Suggestion: Check network connectivity or DNS resolution")
        elif exc.phase == httpx.TimeoutPhase.WRITE:
            print("→ Suggestion: Check upload speed or reduce payload size")
        elif exc.phase == httpx.TimeoutPhase.READ_HEADERS:
            print("→ Suggestion: Server is slow to respond, consider increasing timeout")
        elif exc.phase == httpx.TimeoutPhase.READ_BODY:
            print("→ Suggestion: Large response body, consider streaming or increasing timeout")
    
    print()
    
    # Example 2: Different timeout types
    print("Example 2: Different timeout types with phases")
    print("-" * 50)
    
    timeout_examples = [
        (httpx.ConnectTimeout("Connection timeout"), "DNS/TCP handshake"),
        (httpx.WriteTimeout("Write timeout"), "Uploading request body"),
        (httpx.ReadTimeout("Read timeout", phase=httpx.TimeoutPhase.READ_HEADERS), "Waiting for response headers"),
        (httpx.ReadTimeout("Read timeout", phase=httpx.TimeoutPhase.READ_BODY), "Reading response body"),
        (httpx.PoolTimeout("Pool timeout"), "Acquiring connection from pool"),
    ]
    
    for exc, description in timeout_examples:
        print(f"{exc.__class__.__name__}: {description}")
        print(f"  Phase: {exc.phase.value if exc.phase else 'None'}")
        print()
    
    # Example 3: Logging with phase information
    print("Example 3: Structured logging with phase")
    print("-" * 50)
    
    try:
        raise httpx.ReadTimeout(
            "Read operation timed out",
            phase=httpx.TimeoutPhase.READ_BODY
        )
    except httpx.TimeoutException as exc:
        # Structured logging
        log_data = {
            "error_type": exc.__class__.__name__,
            "error_message": str(exc),
            "timeout_phase": exc.phase.value if exc.phase else None,
        }
        print(f"Log entry: {log_data}")
        
        # Or for monitoring systems
        metrics = {
            "timeout_total": 1,
            f"timeout_{exc.phase.value if exc.phase else 'unknown'}": 1,
        }
        print(f"Metrics: {metrics}")


def real_world_example():
    """Real-world example with actual HTTP request."""
    print("\nReal-world example: Handling timeout with phase information")
    print("-" * 50)
    
    # This would be used in production code like this:
    code_example = '''
import httpx

async def fetch_data(url: str) -> dict:
    """Fetch data with detailed timeout error handling."""
    timeout = httpx.Timeout(5.0, connect=2.0)
    
    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            response = await client.get(url)
            return response.json()
    
    except httpx.ConnectTimeout as exc:
        # Connection phase timeout (DNS/TCP)
        print(f"Failed to connect to {url}")
        print(f"Phase: {exc.phase.value}")
        # Maybe retry with different DNS or check network
        
    except httpx.WriteTimeout as exc:
        # Write phase timeout (uploading request)
        print(f"Failed to send request to {url}")
        print(f"Phase: {exc.phase.value}")
        # Maybe reduce payload size or check upload speed
        
    except httpx.ReadTimeout as exc:
        # Read phase timeout (waiting for response or reading body)
        print(f"Timeout while reading from {url}")
        print(f"Phase: {exc.phase.value}")
        
        if exc.phase == httpx.TimeoutPhase.READ_HEADERS:
            # Server is slow to respond
            print("Server is slow to respond")
        elif exc.phase == httpx.TimeoutPhase.READ_BODY:
            # Response body is large
            print("Response body is large, consider streaming")
    
    except httpx.PoolTimeout as exc:
        # Pool acquisition timeout
        print(f"Failed to acquire connection from pool")
        print(f"Phase: {exc.phase.value}")
        # Maybe increase pool size or reduce concurrent requests
'''
    
    print(code_example)


if __name__ == "__main__":
    example_usage()
    real_world_example()
    
    print("\n" + "=" * 50)
    print("Summary:")
    print("=" * 50)
    print("""
The timeout phase feature allows you to:

1. Identify exactly where in the request/response cycle a timeout occurred
2. Provide better error messages to users
3. Implement phase-specific retry strategies
4. Collect detailed metrics for monitoring
5. Make informed decisions about timeout configuration

Available phases:
- CONNECT: DNS resolution and TCP handshake
- WRITE: Sending request data
- READ_HEADERS: Waiting for response headers
- READ_BODY: Reading response body
- POOL_ACQUISITION: Waiting for connection from pool
""")
