import tempfile
import unittest
from pathlib import Path

from hooks.kubernetes import ManifestError, iter_resources, load_documents


class KubernetesTest(unittest.TestCase):
    def load(self, content):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "resource.yaml"
            path.write_text(content, encoding="utf-8")
            return load_documents(path)

    def test_mixed_documents(self):
        documents = self.load("---\nversion: 1\nkind: Secret\n---\nnull\n---\napiVersion: v1\nkind: Secret\n")
        self.assertEqual(list(iter_resources(documents)), [("document 3", {"apiVersion": "v1", "kind": "Secret"})])

    def test_duplicate_keys(self):
        with self.assertRaisesRegex(ManifestError, "invalid YAML"):
            self.load("data:\n  key: confidential\n  key: duplicate\n")

    def test_invalid_yaml_does_not_echo_input(self):
        with self.assertRaises(ManifestError) as caught:
            self.load("secret: [confidential\n")
        self.assertNotIn("confidential", str(caught.exception))

    def test_yaml_merges(self):
        documents = self.load("base: &base {name: old}\nmetadata: {<<: *base, name: new}\n")
        self.assertEqual(documents[0]["metadata"], {"name": "new"})

    def test_core_list(self):
        resources = list(iter_resources(self.load("apiVersion: v1\nkind: List\nitems:\n  - apiVersion: v1\n    kind: ConfigMap\n")))
        self.assertEqual(resources[0][0], "document 1, items[0]")
        self.assertEqual(resources[0][1]["kind"], "ConfigMap")

    def test_secret_list(self):
        resources = list(iter_resources(self.load("apiVersion: v1\nkind: SecretList\nitems:\n  - metadata: {name: test}\n")))
        self.assertEqual(resources[0][1]["kind"], "Secret")
        self.assertEqual(resources[0][1]["apiVersion"], "v1")

    def test_invalid_list(self):
        with self.assertRaises(ManifestError):
            list(iter_resources(self.load("apiVersion: v1\nkind: List\nitems: [null]\n")))

    def test_recursive_list(self):
        with self.assertRaises(ManifestError):
            list(iter_resources(self.load("&root\napiVersion: v1\nkind: List\nitems: [*root]\n")))

    def test_missing_file(self):
        with tempfile.TemporaryDirectory() as directory:
            with self.assertRaises(ManifestError):
                load_documents(Path(directory) / "missing.yaml")

    def test_duplicate_keys_in_merge_source(self):
        with self.assertRaises(ManifestError):
            self.load("base: &base {value: one, value: two}\nmetadata: {<<: *base}\n")

    def test_list_inherits_outer_sops_metadata(self):
        resources = list(iter_resources(self.load("apiVersion: v1\nkind: List\nsops: {version: 3.9.0}\nitems:\n  - apiVersion: v1\n    kind: Secret\n")))
        self.assertEqual(resources[0][1]["sops"], {"version": "3.9.0"})
