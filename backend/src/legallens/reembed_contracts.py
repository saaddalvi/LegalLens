"""Shim: Contract re-embedding lives in `legallens.contracts.reembed_contracts`; this keeps
`python -m legallens.reembed_contracts` working."""

from .contracts.reembed_contracts import main, reembed

__all__ = ["main", "reembed"]

if __name__ == "__main__":
    raise SystemExit(main())
