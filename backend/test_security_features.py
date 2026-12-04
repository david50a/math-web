import os
import sys
import time
import unittest

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fastapi import HTTPException, Response
from starlette.requests import Request

import main
import security


def _run_coro_sync(coro):
    """Drives simple async FastAPI route/middleware coroutines without creating a Windows socketpair."""
    try:
        coro.send(None)
    except StopIteration as stop:
        return stop.value
    finally:
        coro.close()


def _make_request(
    path: str = "/api/security/telemetry",
    method: str = "GET",
    headers: dict | None = None,
    client_ip: str = "10.0.0.42",
    scheme: str = "https",
    tls_ext: dict | None = None,
) -> Request:
    raw_headers = [
        (k.lower().encode("latin-1"), v.encode("latin-1"))
        for k, v in (headers or {}).items()
    ]
    scope = {
        "type": "http",
        "method": method,
        "path": path,
        "scheme": scheme,
        "http_version": "1.1",
        "headers": raw_headers,
        "client": (client_ip, 54321),
    }
    if tls_ext is not None:
        scope["extensions"] = {"tls": tls_ext}
    return Request(scope)


class TestSecurityEnhancements(unittest.TestCase):
    def test_tls_fingerprint_sources_and_drift(self):
        # 1. JA4 header
        req_ja4 = _make_request(headers={"x-ja4-fingerprint": "t13d1516h2_8daaf6152771_e5627efa2ab1"})
        fp_ja4 = security.extract_tls_fingerprint(req_ja4)
        self.assertEqual(fp_ja4["source"], "ja4_header")
        self.assertEqual(fp_ja4["fingerprint"], "t13d1516h2_8daaf6152771_e5627efa2ab1")

        # 2. JA3 header
        req_ja3 = _make_request(headers={"x-ja3-fingerprint": "771,4865-4866,0-23"})
        fp_ja3 = security.extract_tls_fingerprint(req_ja3)
        self.assertEqual(fp_ja3["source"], "ja3_header")
        self.assertEqual(fp_ja3["fingerprint"], "771,4865-4866,0-23")

        # 3. Direct ASGI TLS extension
        req_asgi = _make_request(tls_ext={"tls_version": "TLSv1.3", "cipher_suite": "TLS_AES_256_GCM_SHA384"})
        fp_asgi = security.extract_tls_fingerprint(req_asgi)
        self.assertEqual(fp_asgi["source"], "asgi_tls")
        self.assertTrue(fp_asgi["fingerprint"].startswith("tls_"))
        self.assertEqual(fp_asgi["tls_version"], "TLSv1.3")

        # 4. Transport profile fallback
        req_http = _make_request(headers={"user-agent": "Mozilla/5.0 Chrome/120.0", "accept-encoding": "gzip, br"})
        fp_http = security.extract_tls_fingerprint(req_http)
        self.assertEqual(fp_http["source"], "http_transport_profile")
        self.assertTrue(fp_http["fingerprint"].startswith("tlsvp_"))

        # 5. Per-user TLS drift detection
        uid = f"user_drift_{int(time.time() * 1000)}"
        r1 = security.observe_tls_fingerprint(fp_ja3, "10.0.0.5", endpoint="/api/auth/signin", user_id=uid)
        self.assertFalse(r1["drift_detected"])
        r2 = security.observe_tls_fingerprint(fp_ja4, "10.0.0.5", endpoint="/api/auth/signin", user_id=uid)
        self.assertTrue(r2["drift_detected"])

    def test_password_failure_rate_and_spike_alert(self):
        tracker = security.PasswordFailureTracker(window_seconds=1800, alert_min_attempts=5, alert_threshold_pct=70.0)
        tracker.record_attempt("192.168.1.99", "a@test.edu", success=True)
        for _ in range(4):
            res = tracker.record_attempt("192.168.1.99", "a@test.edu", success=False)
        self.assertEqual(res["ip_window_attempts"], 5)
        self.assertEqual(res["ip_window_failures"], 4)
        self.assertEqual(res["ip_failure_rate_pct"], 80.0)
        self.assertTrue(res["spike_detected"])

        stats = tracker.get_stats()
        self.assertEqual(stats["total_attempts"], 5)
        self.assertEqual(stats["failed_attempts"], 4)
        self.assertEqual(stats["failure_rate_pct"], 80.0)
        self.assertEqual(len(stats["high_risk_sources"]), 1)
        self.assertEqual(stats["high_risk_sources"][0]["client_ip"], "192.168.1.99")

    def test_auth_known_devices_failure_rate_and_telemetry_endpoints(self):
        ts = int(time.time() * 1000)
        email = f"sec_e2e_{ts}@academy.edu"
        pw = "SecureCipher123!"
        ip = f"10.10.{(ts // 100) % 200}.{ts % 200}"

        req_win = _make_request(
            path="/api/auth/signup",
            method="POST",
            client_ip=ip,
            headers={
                "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/122.0.0.0",
                "x-ja3-fingerprint": f"ja3_win_{ts}",
            },
        )
        res_up = _run_coro_sync(
            main.auth_signup(main.UserSignUp(email=email, password=pw, display_name="Noether"), req_win, Response())
        )
        self.assertTrue(res_up.session_token)

        # Trigger 3 failed password attempts
        for _ in range(3):
            with self.assertRaises(HTTPException) as ctx:
                _run_coro_sync(
                    main.auth_signin(main.UserSignIn(email=email, password="WrongPassword!1"), req_win, Response())
                )
            self.assertEqual(ctx.exception.status_code, 401)

        # Signin from a second device (macOS Safari + JA4)
        req_mac = _make_request(
            path="/api/auth/signin",
            method="POST",
            client_ip=ip,
            headers={
                "user-agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) Safari/605.1.15",
                "x-ja4-fingerprint": f"ja4_mac_{ts}",
            },
        )
        res_in = _run_coro_sync(
            main.auth_signin(main.UserSignIn(email=email, password=pw), req_mac, Response())
        )
        token = f"Bearer {res_in.session_token}"

        # List known devices -> 2 devices with distinct names & TLS fingerprints
        devs = _run_coro_sync(main.list_known_devices_api(authorization=token))["devices"]
        self.assertEqual(len(devs), 2)
        names = {d["device_name"] for d in devs}
        self.assertIn("Chrome on Windows", names)
        self.assertIn("Safari on macOS", names)
        fps = {d["tls_fingerprint"] for d in devs}
        self.assertIn(f"ja3_win_{ts}", fps)
        self.assertIn(f"ja4_mac_{ts}", fps)

        # Update trust & delete first device
        dev0 = devs[0]["id"]
        trust_res = _run_coro_sync(
            main.update_device_trust_api(dev0, main.DeviceTrustUpdate(is_trusted=False), req_mac, authorization=token)
        )
        self.assertFalse(trust_res["device"]["is_trusted"])

        del_res = _run_coro_sync(main.revoke_known_device_api(dev0, req_mac, authorization=token))
        self.assertTrue(del_res["success"])
        devs_after = _run_coro_sync(main.list_known_devices_api(authorization=token))["devices"]
        self.assertEqual(len(devs_after), 1)

        # Telemetry includes TLS fingerprint, password failure rate, and known devices
        tel = _run_coro_sync(main.security_telemetry_api(req_mac))
        self.assertEqual(tel["tls_fingerprint"]["current_client"]["fingerprint"], f"ja4_mac_{ts}")
        self.assertGreaterEqual(tel["password_security"]["failed_attempts"], 3)
        self.assertGreater(tel["password_security"]["failure_rate_pct"], 0.0)
        self.assertGreaterEqual(tel["known_devices"]["total_devices"], 1)


if __name__ == "__main__":
    unittest.main()
