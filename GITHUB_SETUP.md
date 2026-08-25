# GitHub Repository Setup

This file records maintainer-facing repository configuration. User documentation belongs in the README and `docs/`.

Canonical repository: `Karvp/cpython-extensions`.

## Repository settings

Recommended settings:

1. keep `main` as the default branch;
2. require pull requests and normal CI/package checks before merge;
3. disallow force-pushes and branch deletion on `main`;
4. enable dependency graph, Dependabot alerts/updates, CodeQL, secret scanning, and private vulnerability reporting where available;
5. enable push protection where available;
6. prefer signed release tags when maintainer signing is configured.

## PyPI Trusted Publishing

Configure `Karvp/cpython-extensions` as a Trusted Publisher for the `cpython-extensions` PyPI project and create a protected GitHub environment named `pypi`.

The release workflow uses GitHub OIDC; no PyPI API token should be stored in repository secrets. The publishing job is eligible only for the validated stable release channel and stages only wheel/sdist files for PyPI.

If environment reviewers are required, ensure the tag pusher can actually obtain approval (for example, use another eligible reviewer or configure self-review rules appropriately).

## Release version

The source version is `1.3.3`. Release mechanics, preview tags, failure recovery, and artifact verification are documented in [docs/RELEASING.md](docs/RELEASING.md).

Do not move an already-pushed stable tag. If a stable tag is wrong, correct the source and publish a new version.

## Canonical links

- Repository: <https://github.com/Karvp/cpython-extensions>
- Issues: <https://github.com/Karvp/cpython-extensions/issues>
- Documentation: <https://github.com/Karvp/cpython-extensions/blob/main/docs/COMPREHENSIVE_GUIDE.md>
- PyPI: <https://pypi.org/project/cpython-extensions/>

Repository description/topics/labels are tracked in [`.github/REPOSITORY_METADATA.md`](.github/REPOSITORY_METADATA.md).
