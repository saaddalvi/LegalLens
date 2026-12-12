"""Shim: the evaluation runner lives in `legallens.evaluation.runner`; this keeps
`python -m legallens.evaluate` working."""

from .evaluation.runner import main, run_followups, run_retrieval

__all__ = ["main", "run_followups", "run_retrieval"]

if __name__ == "__main__":
    raise SystemExit(main())
