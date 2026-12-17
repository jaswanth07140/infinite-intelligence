import unittest
from unittest.mock import patch

import ii_security


class PublicFetchSecurityTests(unittest.TestCase):
    def test_rejects_non_http_schemes_and_embedded_credentials(self):
        with self.assertRaises(ii_security.UnsafePublicURL):
            ii_security._validated_host("file:///etc/passwd")
        with self.assertRaises(ii_security.UnsafePublicURL):
            ii_security._validated_host("https://user:pass@example.com/")

    def test_rejects_local_hostnames(self):
        for url in ("http://localhost/", "http://router.local/", "http://x.internal/"):
            with self.subTest(url=url), self.assertRaises(ii_security.UnsafePublicURL):
                ii_security._validated_host(url)

    @patch("ii_security.socket.getaddrinfo")
    def test_rejects_private_dns_answer(self, getaddrinfo):
        getaddrinfo.return_value = [(2, 1, 6, "", ("127.0.0.1", 443))]
        with self.assertRaises(ii_security.UnsafePublicURL):
            ii_security._resolve_public_addresses("example.com", 443)

    @patch("ii_security.socket.getaddrinfo")
    def test_rejects_mixed_public_and_private_dns_answers(self, getaddrinfo):
        getaddrinfo.return_value = [
            (2, 1, 6, "", ("93.184.216.34", 443)),
            (2, 1, 6, "", ("10.0.0.2", 443)),
        ]
        with self.assertRaises(ii_security.UnsafePublicURL):
            ii_security._resolve_public_addresses("example.com", 443)

    @patch("ii_security.socket.getaddrinfo")
    def test_accepts_public_dns_answer(self, getaddrinfo):
        getaddrinfo.return_value = [(2, 1, 6, "", ("93.184.216.34", 443))]
        self.assertEqual(
            ii_security._resolve_public_addresses("example.com", 443),
            ["93.184.216.34"],
        )

    @patch("ii_security._request_once")
    def test_redirects_are_revalidated(self, request_once):
        request_once.side_effect = [
            (302, {"location": "https://localhost/"}, b""),
        ]
        with self.assertRaises(ii_security.UnsafePublicURL):
            ii_security.fetch_public_url("https://example.com/")

    @patch("ii_security._request_once")
    def test_https_downgrade_is_rejected(self, request_once):
        request_once.return_value = (302, {"location": "http://example.com/"}, b"")
        with self.assertRaises(ii_security.UnsafePublicURL):
            ii_security.fetch_public_url("https://example.com/")

    @patch("ii_security._request_once")
    def test_public_response_returns_final_url(self, request_once):
        request_once.return_value = (200, {"content-type": "text/plain"}, b"ok")
        status, headers, body, final_url = ii_security.fetch_public_url(
            "https://example.com/"
        )
        self.assertEqual(status, 200)
        self.assertEqual(body, b"ok")
        self.assertEqual(final_url, "https://example.com/")


if __name__ == "__main__":
    unittest.main()
