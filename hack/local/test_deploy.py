#!/usr/bin/env python3
"""What the deploy step copies into the demo application's Secret. No cluster: a Cluster that keeps
its Secrets in memory.

  python3 -m unittest hack/local/test_deploy.py
"""
import base64
import json
import os
import sys
import unittest
import unittest.mock
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.dont_write_bytecode = True     # hack/__pycache__ holds a tracked file that imports would rewrite
import deploy  # noqa: E402

AGENT = json.dumps({"key": "the-agent-key", "metadata": {"role": "agent"}})
OPERATOR = json.dumps({"key": "the-operator-key", "metadata": {"role": "operator"}})
SANDBOX = "the-opensandbox-key"


class MemoryCluster(deploy.Cluster):
    """deploy.Cluster with the Secrets kept in a dict; values are plain text here."""

    def __init__(self, secrets):
        super().__init__("not-run")
        self.secrets = {namespace: dict(entries) for namespace, entries in secrets.items()}
        self.written = []
        self.commands = []

    def run(self, *args, stdin=None, check=True):
        self.commands.append(args)
        if args[0] == "-n" and args[2:4] == ("get", "secret"):
            namespace, name = args[1], args[4]
            entries = self.secrets.get(namespace, {}).get(name)
            if entries is None:
                return SimpleNamespace(returncode=1, stdout="", stderr="NotFound")
            return SimpleNamespace(returncode=0, stderr="", stdout=json.dumps(
                {"data": {key: base64.b64encode(value.encode()).decode() for key, value in entries.items()}}))
        if args[2:4] == ("rollout", "restart"):
            return SimpleNamespace(returncode=0, stdout="", stderr="")
        raise AssertionError(f"unexpected command: {args}")

    def secret_exists(self, namespace, name):
        return name in self.secrets.get(namespace, {})

    def put_secret(self, namespace, name, data, replace=False):
        if not replace and self.secret_exists(namespace, name):
            return False
        self.secrets.setdefault(namespace, {})[name] = dict(data)
        self.written.append((namespace, name))
        return True


def cluster():
    return MemoryCluster({
        "inference": {"mcp-api-keys": {"agent": AGENT, "operator": OPERATOR}},
        "opensandbox-system": {"opensandbox-api-key": {"api-key": SANDBOX}},
        "monitoring": {"grafana-admin": {"admin-user": "admin", "admin-password": "kept"}},
        "demo": {"demo-app": {"mcp-agent": "what stood before", "image-backend": "stub"}},
    })


class ApiKey(unittest.TestCase):
    def test_the_key_field_of_an_entry(self):
        self.assertEqual(deploy.api_key(AGENT), "the-agent-key")
        self.assertEqual(deploy.api_key(OPERATOR), "the-operator-key")

    def test_nothing_else_is_an_entry(self):
        for entry in (json.dumps("a-bare-key"), json.dumps({"metadata": {"role": "agent"}}),
                      json.dumps({"key": ""}), json.dumps({"key": 42}), "not json the-bare-key"):
            with self.subTest(entry=entry):
                with self.assertRaises(ValueError) as raised:
                    deploy.api_key(entry)
                # the reason is named, the content of the entry is not repeated
                self.assertNotIn("bare-key", str(raised.exception))


class DemoAppSecret(unittest.TestCase):
    def setUp(self):
        self.environment = unittest.mock.patch.dict(os.environ, {}, clear=False)
        self.environment.start()
        for name in ("IMAGE_API_KEY", "AZURE_IMAGE_ENDPOINT", "AZURE_IMAGE_DEPLOYMENT", "AZURE_IMAGE_KEY",
                     "AIL_IMAGE_BACKEND", "AIL_IMAGE_MODEL", "AIL_IMAGE_BASE_URL", "AIL_WARM",
                     "AIL_IMAGE_PIXELS", "AIL_ZHIPU_VISION_MODEL", "AIL_IMAGE_FALLBACK",
                     "AIL_AZURE_IMAGE_QUALITY", "AIL_AZURE_RACE"):
            os.environ.pop(name, None)

    def tearDown(self):
        self.environment.stop()

    def test_the_keys_alone_are_copied(self):
        cluster_ = cluster()
        deploy.ensure_secrets(cluster_, {"demo-app"})
        copied = cluster_.secrets["demo"]["demo-app"]
        self.assertEqual(copied["mcp-agent"], "the-agent-key")
        self.assertEqual(copied["mcp-operator"], "the-operator-key")
        for value in copied.values():
            self.assertNotIn("metadata", value)

    def test_the_opensandbox_key_is_copied_as_it_is(self):
        cluster_ = cluster()
        deploy.ensure_secrets(cluster_, {"demo-app"})
        self.assertEqual(cluster_.secrets["demo"]["demo-app"]["opensandbox-api-key"], SANDBOX)

    @staticmethod
    def restarts(cluster_):
        return [args for args in cluster_.commands if args[2:5] == ("rollout", "restart", "deployment/demo-app")]

    def test_a_changed_secret_restarts_the_application(self):
        cluster_ = cluster()
        deploy.ensure_secrets(cluster_, {"demo-app"})
        self.assertEqual(len(self.restarts(cluster_)), 1)
        # With nothing left to change, a second deploy restarts nothing.
        once_more = MemoryCluster(cluster_.secrets)
        deploy.ensure_secrets(once_more, {"demo-app"})
        self.assertEqual(self.restarts(once_more), [])

    def test_no_other_secret_is_touched(self):
        cluster_ = cluster()
        deploy.ensure_secrets(cluster_, {"demo-app"})
        self.assertEqual(cluster_.written, [("demo", "demo-app")])
        self.assertEqual(cluster_.secrets["inference"]["mcp-api-keys"], {"agent": AGENT, "operator": OPERATOR})
        self.assertEqual(cluster_.secrets["monitoring"]["grafana-admin"]["admin-password"], "kept")

    def test_an_entry_without_a_key_stops_before_anything_is_written(self):
        cluster_ = cluster()
        cluster_.secrets["inference"]["mcp-api-keys"]["agent"] = json.dumps({"metadata": {"role": "agent"}})
        with self.assertRaises(SystemExit) as stopped:
            deploy.ensure_secrets(cluster_, {"demo-app"})
        self.assertIn("inference/mcp-api-keys", str(stopped.exception))
        self.assertEqual(cluster_.written, [])
        self.assertEqual(cluster_.secrets["demo"]["demo-app"]["mcp-agent"], "what stood before")


if __name__ == "__main__":
    unittest.main()
