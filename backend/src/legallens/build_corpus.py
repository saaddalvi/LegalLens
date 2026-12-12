"""Shim: the Corpus builder lives in `legallens.law.build_corpus`; this keeps
`python -m legallens.build_corpus` working."""

from .law.build_corpus import build, main

__all__ = ["build", "main"]

if __name__ == "__main__":
    raise SystemExit(main())
