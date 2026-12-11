# containeroo pre-commit-hooks

Pre-commit hooks for Kubernetes manifests and text files.

Add the hooks to your project's `.pre-commit-config.yaml` using a released tag (replace the example tag with the release containing these changes):

```yaml
repos:
  - repo: https://github.com/containeroo/pre-commit-hooks
    rev: v0.0.14
    hooks:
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

## Development

```sh
make install
make test
```
