"""Require a namespace on Kubernetes resources unless explicitly excluded."""

import argparse
import sys

from hooks.kubernetes import ManifestError, iter_resources, load_documents


# These cluster-scoped resources do not require a namespace.
DEFAULT_IGNORED_KINDS = (
    "Namespace", "ClusterRole", "ClusterRoleBinding", "PersistentVolume",
    "StorageClass", "IngressClass", "CustomResourceDefinition",
)


def kubernetes_manifest_has_namespace(manifest):
    """Return whether a resource declares a nonempty namespace."""
    metadata = manifest.get("metadata")
    if not isinstance(metadata, dict):
        return False
    namespace = metadata.get("namespace")
    return isinstance(namespace, str) and bool(namespace.strip())


def is_ignored_kubernetes_kind(manifest, ignored_kinds):
    """Skip configured kinds and local Kustomize configuration objects."""
    kind = manifest["kind"].lower()
    api_group = manifest["apiVersion"].partition("/")[0]
    return kind in ignored_kinds or (
        kind == "kustomization" and api_group == "kustomize.config.k8s.io"
    )


def main(argv=None):
    """Check every Kubernetes resource in the supplied YAML files."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("filenames", nargs="*")
    parser.add_argument(
        "--ignore-kind", "-i", action="append", default=[], metavar="KIND",
        help="additional kind to ignore (case insensitive; repeatable)",
    )
    args = parser.parse_args(argv)
    ignored = {kind.lower() for kind in (*DEFAULT_IGNORED_KINDS, *args.ignore_kind)}
    result = 0
    for filename in args.filenames:
        try:
            for location, manifest in iter_resources(load_documents(filename)):
                if is_ignored_kubernetes_kind(manifest, ignored):
                    continue
                if not kubernetes_manifest_has_namespace(manifest):
                    print(f"{filename}: {location}: {manifest['kind']} missing namespace")
                    result = 1
        except ManifestError as error:
            print(f"{filename}: {error}", file=sys.stderr)
            result = 1
    return result


if __name__ == "__main__":
    sys.exit(main())
