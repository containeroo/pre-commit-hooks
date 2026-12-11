"""Shared YAML loading and Kubernetes resource traversal."""

from pathlib import Path

import yaml
from yaml.constructor import ConstructorError
from yaml.nodes import MappingNode, ScalarNode, SequenceNode


class ManifestError(Exception):
    """Report a safe input error without including YAML contents."""


class UniqueKeyLoader(yaml.SafeLoader):
    """Reject duplicate explicit mapping keys instead of silently overwriting them."""

    def construct_document(self, node):
        """Validate every mapping before SafeLoader flattens YAML merges."""
        self._check_keys(node, set())
        return super().construct_document(node)

    def _check_keys(self, node, visited):
        """Reject duplicate explicit keys throughout the YAML node graph."""
        if id(node) in visited:
            return
        visited.add(id(node))
        if isinstance(node, SequenceNode):
            for item in node.value:
                self._check_keys(item, visited)
        if not isinstance(node, MappingNode):
            return

        seen = set()
        for key_node, value_node in node.value:
            if not isinstance(key_node, ScalarNode):
                raise ConstructorError(None, None, "non-scalar key", key_node.start_mark)
            if key_node.tag == "tag:yaml.org,2002:merge":
                key = ("merge",)
            else:
                key = self.construct_object(key_node, deep=False)
            if key in seen:
                raise ConstructorError(None, None, "duplicate mapping key", key_node.start_mark)
            seen.add(key)
            self._check_keys(value_node, visited)


def load_documents(filename):
    """Load all YAML documents, rejecting malformed or unreadable input."""
    try:
        with Path(filename).expanduser().open(encoding="utf-8-sig") as stream:
            return list(yaml.load_all(stream, Loader=UniqueKeyLoader))
    except yaml.YAMLError as error:
        mark = getattr(error, "problem_mark", None)
        location = f" at line {mark.line + 1}, column {mark.column + 1}" if mark else ""
        raise ManifestError(f"invalid YAML{location}") from None
    except (OSError, UnicodeError, RecursionError):
        raise ManifestError("unable to read YAML") from None


def is_kubernetes_manifest(document):
    """Identify a Kubernetes-style resource by its API version and kind."""
    return (
        isinstance(document, dict)
        and isinstance(document.get("apiVersion"), str)
        and bool(document["apiVersion"].strip())
        and isinstance(document.get("kind"), str)
        and bool(document["kind"].strip())
    )


def iter_resources(documents):
    """Yield resource locations and documents, including core Kubernetes Lists."""
    for index, document in enumerate(documents, 1):
        try:
            yield from _iter_resource(document, f"document {index}", set())
        except RecursionError:
            raise ManifestError(f"document {index}: Kubernetes List nested too deeply") from None


def _iter_resource(document, location, ancestors, inherited_sops=None):
    """Traverse core Lists, retaining outer SOPS metadata for their items."""
    if not is_kubernetes_manifest(document):
        return
    if document["apiVersion"] != "v1" or document["kind"] not in {"List", "SecretList"}:
        if inherited_sops is not None and "sops" not in document:
            document = {**document, "sops": inherited_sops}
        yield location, document
        return

    if id(document) in ancestors:
        raise ManifestError(f"{location}: recursive Kubernetes List")
    items = document.get("items")
    if not isinstance(items, list):
        raise ManifestError(f"{location}: Kubernetes List items must be a sequence")
    ancestors = ancestors | {id(document)}
    inherited_sops = document.get("sops", inherited_sops)
    for index, item in enumerate(items):
        item_location = f"{location}, items[{index}]"
        if not isinstance(item, dict) or id(item) in ancestors:
            raise ManifestError(f"{item_location}: invalid Kubernetes List item")
        if document["kind"] == "SecretList":
            if item.get("apiVersion", "v1") != "v1" or item.get("kind", "Secret") != "Secret":
                raise ManifestError(f"{item_location}: invalid SecretList item")
            item = {"apiVersion": "v1", "kind": "Secret", **item}
        if not is_kubernetes_manifest(item):
            raise ManifestError(f"{item_location}: invalid Kubernetes List item")
        yield from _iter_resource(item, item_location, ancestors, inherited_sops)
