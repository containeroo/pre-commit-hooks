# containeroo pre-commit-hooks

Pre-commit hooks for Kubernetes manifests and text files.

Add the hooks to your project's `.pre-commit-config.yaml` using a released tag (replace the example tag with the release containing these changes):

```yaml
repos:
  - repo: https://github.com/containeroo/pre-commit-hooks
    rev: v0.1.0
    hooks:
      - id: forbid-secrets
      - id: namespaced
        args: [--ignore-kind, ClusterIssuer, --ignore-kind, GatewayClass]
      - id: forbidden_pattern
        args: [--forbidden-pattern, 'example\.com']
```

```sh
pre-commit install --install-hooks
pre-commit run --all-files
```

## namespaced

Checks Kubernetes resources in YAML files for `metadata.namespace`. Non-Kubernetes documents are ignored. Every document and core Kubernetes List item is checked independently. Invalid YAML and unreadable files fail the hook.

By default, Namespace, ClusterRole, ClusterRoleBinding, PersistentVolume, StorageClass, IngressClass, CustomResourceDefinition and local Kustomize configuration objects are ignored. Add exceptions with repeatable `--ignore-kind KIND` (or `-i KIND`), case-insensitively. The hook does not discover resource scope from a live Kubernetes API.

## forbidden_pattern

Rejects text files matching a configured case-insensitive regular expression. Supply one or more `--forbidden-pattern PATTERN` (or `-f PATTERN`) arguments. Environment variables in patterns are expanded before compiling; set referenced variables before running the hook. Escape regex metacharacters when matching literal text. The hook reports filenames and match counts without printing matched content or expanded patterns. Binary files are excluded by pre-commit; direct invocations skip files containing NUL bytes. Unreadable files and invalid UTF-8 fail.

## forbid-secrets

Checks core Kubernetes Secrets (`apiVersion: v1`, `kind: Secret`), including multi-document YAML and Kubernetes `List` and `SecretList` items. Every value in `data` and `stringData` must be a SOPS-encrypted string, and a Secret containing values must have SOPS metadata with an encrypted MAC, version and key source. Base64 alone is not encryption. Empty Secrets and deletion patches without values pass; malformed mappings, partially encrypted Secrets and invalid YAML fail.

Other YAML resources, including Echo Secrets, ExternalSecrets and SealedSecrets, are not subject to this encryption check. Secret generators, embedded YAML strings, credentials in other fields and other secret formats are outside the hook's scope. This is a structural check, not cryptographic validation of ciphertext or MACs. It does not require the `sops` executable or decryption keys, and it never prints Secret values. For encrypted Kubernetes Lists, outer SOPS metadata can cover their items.

Replace the archived `sops-pre-commit` dependency with this hook. No additional arguments are required.

## Development

```sh
make install
make test
```

## License

Apache-2.0. See [LICENSE](LICENSE).
