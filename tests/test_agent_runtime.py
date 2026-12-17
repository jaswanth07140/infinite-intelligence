import os
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path

from agent_runtime import AgentRuntime
import spark


class AgentRuntimeTests(unittest.TestCase):
    def test_workspace_file_lifecycle(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            written = runtime.call("write_file", {"path": "nested/demo.txt", "content": "hello"})
            self.assertTrue(written["ok"])
            read = runtime.call("read_file", {"path": "nested/demo.txt"})
            self.assertEqual(read["result"]["content"], "hello")
            appended = runtime.call("append_file", {"path": "nested/demo.txt", "content": " world"})
            self.assertTrue(appended["ok"])
            listed = runtime.call("list_files", {"path": "nested"})
            self.assertEqual(listed["result"]["entries"][0]["name"], "demo.txt")
            deleted = runtime.call("delete_file", {"path": "nested/demo.txt"})
            self.assertTrue(deleted["ok"])

    def test_workspace_blocks_paths_outside_workspace(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            target = Path(outside) / "private.txt"
            target.write_text("secret")
            result = runtime.call("read_file", {"path": str(target)})
            self.assertFalse(result["ok"])
            self.assertIn("PermissionError", result["error"])

    def test_shell_tools_are_available_only_in_trusted_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            workspace = AgentRuntime(workspace=tmp, mode="workspace")
            self.assertNotIn("run_command", [t["name"] for t in workspace.describe_tools()])
            denied = workspace.call("run_command", {"command": "echo blocked"})
            self.assertFalse(denied["ok"])
            trusted = AgentRuntime(workspace=tmp, mode="trusted")
            self.assertIn("run_command", [t["name"] for t in trusted.describe_tools()])
            result = trusted.call("run_command", {"command": "python -c \"print('trusted-ok')\""})
            self.assertTrue(result["ok"])
            self.assertEqual(result["result"]["returncode"], 0)
            self.assertIn("trusted-ok", result["result"]["output"])


    def test_workspace_rejects_symlink_escape(self):
        with tempfile.TemporaryDirectory() as tmp, tempfile.TemporaryDirectory() as outside:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            target = Path(outside) / "secret.txt"
            target.write_text("not allowed")
            (Path(tmp) / "linked").symlink_to(outside, target_is_directory=True)
            result = runtime.call("write_file", {"path": "linked/new.txt", "content": "blocked"})
            self.assertFalse(result["ok"])
            self.assertFalse((Path(outside) / "new.txt").exists())

    def test_write_file_replaces_existing_content_atomically(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            target = Path(tmp) / "note.txt"
            target.write_text("old")
            result = runtime.call("write_file", {"path": "note.txt", "content": "new complete content"})
            self.assertTrue(result["ok"])
            self.assertEqual(target.read_text(), "new complete content")
            self.assertFalse(list(Path(tmp).glob(".ii-write-*.tmp")))

    def test_failed_atomic_replace_preserves_original_file(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            target = Path(tmp) / "note.txt"
            target.write_text("original")
            with patch("agent_runtime.os.replace", side_effect=OSError("simulated replace failure")):
                result = runtime.call("write_file", {"path": "note.txt", "content": "partial"})
            self.assertFalse(result["ok"])
            self.assertEqual(target.read_text(), "original")
            self.assertFalse(list(Path(tmp).glob(".ii-write-*.tmp")))
    def test_read_file_rejects_oversized_input_without_truncating_silently(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            target = Path(tmp) / "large.txt"
            target.write_bytes(b"x" * 1_000_001)
            result = runtime.call("read_file", {"path": "large.txt"})
            self.assertFalse(result["ok"])
            self.assertIn("read limit", result["error"])

    def test_write_file_enforces_size_limit_and_private_mode(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            oversized = runtime.call("write_file", {
                "path": "too-large.txt", "content": "x" * 1_000_001
            })
            self.assertFalse(oversized["ok"])
            self.assertFalse((Path(tmp) / "too-large.txt").exists())

            target = Path(tmp) / "private.txt"
            target.write_text("old")
            result = runtime.call("write_file", {
                "path": "private.txt", "content": "new private text"
            })
            self.assertTrue(result["ok"])
            if os.name == "posix":
                self.assertEqual(target.stat().st_mode & 0o777, 0o600)

    def test_append_file_enforces_per_call_and_total_limits(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            too_large = runtime.call("append_file", {
                "path": "note.txt", "content": "x" * 250_001
            })
            self.assertFalse(too_large["ok"])
            self.assertFalse((Path(tmp) / "note.txt").exists())

            target = Path(tmp) / "near-limit.txt"
            target.write_bytes(b"x" * 4_900_000)
            result = runtime.call("append_file", {
                "path": "near-limit.txt", "content": "y" * 200_000
            })
            self.assertFalse(result["ok"])
            self.assertEqual(target.stat().st_size, 4_900_000)

    def test_list_files_is_bounded_and_reports_truncation(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            for index in range(205):
                (Path(tmp) / f"item-{index:03}.txt").write_text("x")
            result = runtime.call("list_files", {"path": "."})
            self.assertTrue(result["ok"])
            self.assertEqual(len(result["result"]["entries"]), 200)
            self.assertTrue(result["result"]["truncated"])
            self.assertEqual(result["result"]["limit"], 200)

    def test_search_and_fetch_reject_oversized_inputs(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            search = runtime.call("web_search", {"query": "x" * 4_001})
            self.assertFalse(search["ok"])
            self.assertIn("character limit", search["error"])
            fetch = runtime.call("fetch_url", {"url": "https://example.com/" + "x" * 8_200})
            self.assertFalse(fetch["ok"])
            self.assertIn("character limit", fetch["error"])

    def test_fetch_url_rejects_local_addresses(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            result = runtime.call("fetch_url", {"url": "http://127.0.0.1/"})
            self.assertFalse(result["ok"])

    def test_trusted_command_output_is_bounded(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="trusted")
            result = runtime.call("run_command", {
                "command": "python -c \"import sys; sys.stdout.write('x' * 200000)\""
            })
            self.assertTrue(result["ok"])
            self.assertEqual(result["result"]["output_bytes"], 200000)
            self.assertTrue(result["result"]["output_truncated"])
            self.assertLessEqual(len(result["result"]["output"]), 50000)

    def test_stop_switch_terminates_running_command(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="trusted")
            with patch("agent_state.stop_requested", side_effect=[False, True, True]):
                result = runtime.call("run_command", {
                    "command": "python -c \"import time; time.sleep(10)\"",
                    "timeout_seconds": 20,
                })
            self.assertFalse(result["ok"])
            self.assertTrue(result["result"]["stopped"])


    def test_fetch_url_pins_the_validated_ip_for_connection(self):
        from unittest.mock import MagicMock, sentinel
        from agent_runtime import _PinnedHTTPConnection

        connection = _PinnedHTTPConnection("public.example", 80, "93.184.216.34")
        with patch("agent_runtime.socket.create_connection", return_value=sentinel.socket) as connect:
            connection.connect()
        connect.assert_called_once_with(("93.184.216.34", 80), connection.timeout,
                                        connection.source_address)
        self.assertIs(connection.sock, sentinel.socket)

    def test_fetch_url_rejects_private_dns_answer(self):
        from socket import AF_INET, SOCK_STREAM

        record = (AF_INET, SOCK_STREAM, 6, "", ("127.0.0.1", 80))
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            with patch("agent_runtime.socket.getaddrinfo", return_value=[record]):
                result = runtime.call("fetch_url", {"url": "http://public.example/"})
        self.assertFalse(result["ok"])
        self.assertIn("publicly routable", result["error"])

    def test_fetch_url_revalidates_redirect_host_before_connecting(self):
        import socket
        from email.message import Message
        from unittest.mock import MagicMock

        headers = Message()
        fake_response = MagicMock()
        fake_response.status = 302
        fake_response.getheader.return_value = "http://internal.example/private"
        fake_response.headers = headers
        fake_connection = MagicMock()
        fake_connection.getresponse.return_value = fake_response

        public_record = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 80))
        private_record = (socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.0.0.5", 80))
        def resolve(host, port, **kwargs):
            return [public_record] if host == "public.example" else [private_record]

        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            with patch("agent_runtime.socket.getaddrinfo", side_effect=resolve), \
                 patch("agent_runtime._PinnedHTTPConnection", return_value=fake_connection) as connection:
                result = runtime.call("fetch_url", {"url": "http://public.example/start"})
        self.assertFalse(result["ok"])
        self.assertIn("publicly routable", result["error"])
        connection.assert_called_once()
        fake_connection.close.assert_called_once()


    def test_https_fetch_preserves_hostname_for_tls_verification(self):
        from unittest.mock import MagicMock, sentinel
        from agent_runtime import _PinnedHTTPSConnection

        connection = _PinnedHTTPSConnection("secure.example", 443, "93.184.216.34")
        context = MagicMock()
        context.wrap_socket.return_value = sentinel.tls_socket
        connection._context = context
        with patch("agent_runtime.socket.create_connection", return_value=sentinel.raw_socket) as connect:
            connection.connect()
        connect.assert_called_once_with(("93.184.216.34", 443), connection.timeout,
                                        connection.source_address)
        context.wrap_socket.assert_called_once_with(sentinel.raw_socket,
                                                    server_hostname="secure.example")
        self.assertIs(connection.sock, sentinel.tls_socket)


    def test_search_requires_nonempty_query(self):
        with tempfile.TemporaryDirectory() as tmp:
            runtime = AgentRuntime(workspace=tmp, mode="workspace")
            result = runtime.call("web_search", {"query": ""})
            self.assertFalse(result["ok"])


class SparkStructuredResponseTests(unittest.TestCase):
    def test_parse_tool_call(self):
        result = spark.parse('{"tool":"write_file","args":{"path":"a.txt","content":"hi"}}')
        self.assertEqual(result["tool"], "write_file")
        self.assertEqual(result["args"]["path"], "a.txt")

    def test_parse_nested_tool_call(self):
        result = spark.parse('{"tool":{"name":"read_file","args":{"path":"README.md"}}}')
        self.assertEqual(result["tool"], "read_file")
        self.assertEqual(result["args"]["path"], "README.md")

    def test_parse_done(self):
        result = spark.parse('{"done":"Finished the task."}')
        self.assertEqual(result["done"], "Finished the task.")


if __name__ == "__main__":
    unittest.main()
