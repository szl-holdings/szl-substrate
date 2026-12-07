# PyPI readback — 2026-12-07

This receipt corrects the older install-section statement that the package was
not yet on PyPI. A fresh public readback returns **HTTP 200** for
https://pypi.org/pypi/szl-substrate/json and serves **szl-substrate==0.1.0**.
The GitHub repository has the exact `v0.1.0` tag.

## Public artifact hashes

- Wheel `szl_substrate-0.1.0-py3-none-any.whl`
  - SHA256: `33f2fb25c0f4816b25d5071a8fb73c69206a2de6ebec8ab82de8fbae52565255`
- sdist `szl_substrate-0.1.0.tar.gz`
  - SHA256: `0ddb116e9b3a571655e1edeeeb0f3ba1bfd3c6e551d72bd8a81addaf975b135b`

PyPI project URLs point back to this repository. This verifies public
publication and tag/version parity; it does not, by itself, prove Trusted
Publisher configuration or PEP 740 provenance.

## Runtime boundary

The package is public, but the dated application parity section remains valid:
the a11oy and killinchu applications still use guarded imports and their
vendored copies unless a separate source/runtime parity receipt proves package
adoption. Publication is not deployment.

Follow-up: compare these hashes with the `v0.1.0` release workflow artifacts and
record provenance separately before changing any deployment claim.
