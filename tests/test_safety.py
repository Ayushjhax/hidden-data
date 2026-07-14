from hunter.safety import is_safe_http_url, sanitize_request_headers


def test_url_safety_blocks_non_public_targets():
    blocked = [
        "file:///etc/passwd",
        "ftp://example.com/data",
        "http://localhost/api",
        "http://service.local/api",
        "http://127.0.0.1/api",
        "http://10.0.0.1/api",
        "http://169.254.169.254/latest/meta-data",
        "https://[::1]/api",
    ]

    for url in blocked:
        assert not is_safe_http_url(url)


def test_url_safety_allows_public_http_urls():
    assert is_safe_http_url("https://example.com/api/events?format=json")
    assert is_safe_http_url("http://api.example.org/v1/events")


def test_header_sanitizer_drops_sensitive_headers_by_default():
    headers = sanitize_request_headers(
        {
            "Authorization": "Bearer secret",
            "Cookie": "session=secret",
            "Host": "example.com",
            "Accept": "application/json",
            "X-Trace-Id": "abc",
        }
    )

    assert headers == {"Accept": "application/json", "X-Trace-Id": "abc"}


def test_header_sanitizer_can_explicitly_keep_sensitive_headers():
    headers = sanitize_request_headers(
        {"Authorization": "Bearer secret", "Host": "example.com"},
        include_sensitive=True,
    )

    assert headers == {"Authorization": "Bearer secret"}
