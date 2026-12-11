"""Reject Kubernetes Secrets containing values that are not SOPS-encrypted."""

import argparse
import base64
import binascii
import re
import sys

from hooks.kubernetes import ManifestError, iter_resources, load_documents


# SOPS encrypts string values using this authenticated encryption envelope.
ENCRYPTED_VALUE = re.compile(
    r"ENC\[AES256_GCM,data:([^,]*),iv:([^,]+),tag:([^,]+),type:str\]"
)

# SOPS supports these key metadata collections, including grouped keys.
KEY_SOURCES = ("age", "pgp", "kms", "gcp_kms", "azure_kv", "hc_vault", "key_groups")


def is_encrypted(value):
    """Recognize a complete SOPS string envelope with valid Base64 components."""
    if not isinstance(value, str):
        return False
    match = ENCRYPTED_VALUE.fullmatch(value)
    if match is None:
        return False
    try:
        _, iv, tag = (base64.b64decode(part, validate=True) for part in match.groups())
    except (ValueError, binascii.Error):
        return False
    return bool(iv) and bool(tag)


def has_sops_metadata(document):
    """Check for SOPS version, encrypted MAC and at least one key source."""
    metadata = document.get("sops")
    if not isinstance(metadata, dict):
        return False
    version = metadata.get("version")
    if not isinstance(version, str) or not version.strip():
        return False
    if not is_encrypted(metadata.get("mac")):
        return False
    return any(isinstance(metadata.get(key), list) and metadata[key] for key in KEY_SOURCES)


def secret_errors(document):
    """Yield structural encryption errors for a core Kubernetes Secret only."""
    if document["apiVersion"] != "v1" or document["kind"] != "Secret":
        return

    has_values = False
    for field in ("data", "stringData"):
        values = document.get(field)
        if values is None:
            continue
        if not isinstance(values, dict):
            yield f"{field} must be a mapping"
            continue
        for key, value in values.items():
            has_values = True
            if not isinstance(key, str) or not re.fullmatch(r"[A-Za-z0-9._-]+", key):
                yield f"{field} contains an invalid Secret key"
                continue
            if not is_encrypted(value):
                yield f"unencrypted {field}.{key}"

    # Empty Secrets and deletion patches without values contain no credentials.
    if has_values and not has_sops_metadata(document):
        yield "missing or invalid SOPS metadata"


def main(argv=None):
    """Check all Secret resources without exposing their credential values."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("filenames", nargs="*")
    args = parser.parse_args(argv)
    result = 0
    for filename in args.filenames:
        try:
            for location, document in iter_resources(load_documents(filename)):
                for error in secret_errors(document):
                    print(f"{filename}: {location}: Kubernetes Secret: {error}")
                    result = 1
        except ManifestError as error:
            print(f"{filename}: {error}", file=sys.stderr)
            result = 1
    return result


if __name__ == "__main__":
    sys.exit(main())
