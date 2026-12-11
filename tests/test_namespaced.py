import contextlib
import io
from pathlib import Path
import tempfile
import unittest

from hooks.namespaced import main


class NamespacedTest(unittest.TestCase):
    def run_hook(self, content, *args):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "manifest.yaml"
            path.write_text(content, encoding="utf-8")
            output = io.StringIO()
            with contextlib.redirect_stdout(output), contextlib.redirect_stderr(output):
                result = main([*args, str(path)])
            return result, output.getvalue()

    def test_namespace(self):
        self.assertEqual(self.run_hook("apiVersion: v1\nkind: Secret\nmetadata: {namespace: default}\n")[0], 0)

    def test_missing_namespace(self):
        for metadata in ("{}", "null", "{namespace: ''}", "{namespace: ' '}"):
            with self.subTest(metadata=metadata):
                self.assertEqual(self.run_hook(f"apiVersion: v1\nkind: Secret\nmetadata: {metadata}\n")[0], 1)

    def test_all_documents_checked(self):
        result, output = self.run_hook("version: 1\nkind: Secret\n---\napiVersion: v1\nkind: Namespace\n---\napiVersion: v1\nkind: Secret\n")
        self.assertEqual(result, 1)
        self.assertIn("document 3", output)

    def test_non_resource_yaml(self):
        self.assertEqual(self.run_hook("version: 1\nkind: Secret\n---\nnull\n---\n[one, two]\n")[0], 0)

    def test_ignore_kinds(self):
        self.assertEqual(self.run_hook("apiVersion: v1\nkind: Namespace\n---\napiVersion: cert-manager.io/v1\nkind: ClusterIssuer\n", "-i", "clusterissuer")[0], 0)

    def test_kustomize(self):
        self.assertEqual(self.run_hook("apiVersion: kustomize.config.k8s.io/v1beta1\nkind: Kustomization\n")[0], 0)
        self.assertEqual(self.run_hook("apiVersion: kustomize.toolkit.fluxcd.io/v1\nkind: Kustomization\n")[0], 1)

    def test_list(self):
        result, output = self.run_hook("apiVersion: v1\nkind: List\nitems:\n  - apiVersion: v1\n    kind: Secret\n")
        self.assertEqual(result, 1)
        self.assertIn("items[0]", output)

    def test_invalid_yaml(self):
        self.assertEqual(self.run_hook("broken: [")[0], 1)
