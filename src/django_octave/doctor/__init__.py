"""``doctor``: a read-only check of a generated project's structure.

It reads files and reports findings (a code, a severity, a path, a message and a hint). It
never imports project code, never runs Django and never writes anything.
"""

from __future__ import annotations

from django_octave.doctor.findings import Finding, Report, Severity
from django_octave.doctor.report import diagnose

__all__ = ["Finding", "Report", "Severity", "diagnose"]
