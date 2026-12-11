import contextlib
import io
from pathlib import Path
import tempfile
import unittest

import yaml

from hooks.forbid_secrets import main


# Synthetic envelopes exercise syntax checking, not real encryption.
ENCRYPTED = "ENC[AES256_GCM,data:YWJj,iv:YWJj,tag:YWJj,type:str]"
SOPS = {"version": "3.9.0", "mac": ENCRYPTED, "age": [{"recipient": "age-example", "enc": "example"}]}


def secret(**fields):
    """Build a minimal core Kubernetes Secret fixture."""
    return {"apiVersion": "v1", "kind": "Secret", "metadata": {"name": "example"}, **fields}


class ForbidSecretsTest(unittest.TestCase):
    def run_hook(self, *documents, raw=None):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.yaml"
            content = raw if raw is not None else yaml.safe_dump_all(documents)
            path.write_text(content, encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                result = main([str(path)])
            return result, output.getvalue()

    def test_plaintext(self):
        result, output = self.run_hook(secret(stringData={"password": "confidential"}))
        self.assertEqual(result, 1)
        self.assertIn("stringData.password", output)
        self.assertNotIn("confidential", output)

    def test_base64(self):
        self.assertEqual(self.run_hook(secret(data={"token": "c2VjcmV0"}))[0], 1)

    def test_encrypted(self):
        self.assertEqual(self.run_hook(secret(data={"a": ENCRYPTED}, stringData={"b": ENCRYPTED}, sops=SOPS))[0], 0)

    def test_partially_encrypted(self):
        result, output = self.run_hook(secret(data={"a": ENCRYPTED}, stringData={"b": "plain"}, sops=SOPS))
        self.assertEqual(result, 1)
        self.assertIn("stringData.b", output)
        self.assertNotIn("stringData.a", output)

    def test_encryption_marker_not_envelope(self):
        for value in ("ENC.AES256", ENCRYPTED + " plain", ENCRYPTED.replace("YWJj", "!"), ENCRYPTED.replace("type:str", "type:int")):
            with self.subTest(value=value):
                self.assertEqual(self.run_hook(secret(data={"token": value}, sops=SOPS))[0], 1)

    def test_invalid_sops_metadata(self):
        for metadata in (None, {}, {"mac": ENCRYPTED, "version": "3.9.0"}, {**SOPS, "mac": "plain"}):
            with self.subTest(metadata=metadata):
                self.assertEqual(self.run_hook(secret(data={"token": ENCRYPTED}, sops=metadata))[0], 1)

    def test_empty_secret(self):
        for resource in (secret(), secret(data={}), secret(stringData=None), secret(**{"$patch": "delete"})):
            with self.subTest(resource=resource):
                self.assertEqual(self.run_hook(resource)[0], 0)

    def test_deletion_patch_does_not_bypass_encryption(self):
        self.assertEqual(self.run_hook(secret(stringData={"token": "plain"}, **{"$patch": "delete"}))[0], 1)

    def test_invalid_value_types(self):
        for value in (None, 0, True, [], {}, ""):
            with self.subTest(value=value):
                self.assertEqual(self.run_hook(secret(data={"token": value}, sops=SOPS))[0], 1)

    def test_invalid_data_mapping(self):
        self.assertEqual(self.run_hook(secret(stringData=["plain"]))[0], 1)

    def test_non_kubernetes_secrets(self):
        self.assertEqual(self.run_hook({"version": 1, "kind": "Secret", "metadata": {"name": "slack-token", "scope": "global"}, "spec": {"source": "env", "binding": "ECHO__SECRET_SLACK_TOKEN"}}, {"apiVersion": "example.com/v1", "kind": "Secret", "data": {"token": "plain"}}, {"apiVersion": "external-secrets.io/v1", "kind": "ExternalSecret"}, {"apiVersion": "bitnami.com/v1alpha1", "kind": "SealedSecret"})[0], 0)

    def test_multiple_documents(self):
        result, output = self.run_hook(secret(data={"encrypted": ENCRYPTED}, sops=SOPS), None, secret(data={"unencrypted": "plain"}))
        self.assertEqual(result, 1)
        self.assertIn("document 3", output)
        self.assertNotIn("document 1", output)

    def test_nested_list(self):
        result, output = self.run_hook({"apiVersion": "v1", "kind": "List", "items": [{"apiVersion": "v1", "kind": "List", "items": [secret(data={"token": "plain"})]}]})
        self.assertEqual(result, 1)
        self.assertIn("items[0], items[0]", output)

    def test_secret_list(self):
        self.assertEqual(self.run_hook({"apiVersion": "v1", "kind": "SecretList", "items": [{"data": {"token": "plain"}}]})[0], 1)

    def test_outer_sops_metadata(self):
        self.assertEqual(self.run_hook({"apiVersion": "v1", "kind": "List", "items": [secret(data={"token": ENCRYPTED})], "sops": SOPS})[0], 0)
        self.assertEqual(self.run_hook({"apiVersion": "v1", "kind": "List", "items": [secret(data={"token": "plain"})], "sops": SOPS})[0], 1)

    def test_invalid_yaml(self):
        result, output = self.run_hook(raw="stringData: [confidential")
        self.assertEqual(result, 1)
        self.assertNotIn("confidential", output)

    def test_duplicate_key(self):
        self.assertEqual(self.run_hook(raw=f"apiVersion: v1\nkind: Secret\ndata:\n  token: plain\n  token: '{ENCRYPTED}'\n")[0], 1)

    def test_unreadable_file(self):
        with tempfile.TemporaryDirectory() as directory, contextlib.redirect_stderr(io.StringIO()):
            self.assertEqual(main([str(Path(directory) / "missing.yaml")]), 1)
