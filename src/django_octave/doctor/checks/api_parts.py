"""API parts: models, serializers and viewsets of the domain apps that belong together.

These are ``info`` findings: a model without an API is often intended.
"""

from __future__ import annotations

from django_octave.doctor.catalog import finding
from django_octave.doctor.facts import Facts
from django_octave.doctor.files import ProjectFiles
from django_octave.doctor.findings import Finding
from django_octave.doctor.readers import ClassInfo, classes, is_model, is_viewset


def _classes(files: ProjectFiles, rel: str) -> list[ClassInfo] | None:
    module = files.module(rel)
    return None if module is None else classes(module)


def check(files: ProjectFiles, facts: Facts) -> list[Finding]:
    found: list[Finding] = []
    for app in facts.domain_apps:
        base = f"apps/{app}"
        models = _classes(files, f"{base}/models.py")
        serializers = _classes(files, f"{base}/serializers.py")
        views = _classes(files, f"{base}/views.py")
        if models is None or serializers is None:
            continue  # a missing file is a stub finding, an unparsable one a file finding
        serialized = {s.meta_model for s in serializers if s.meta_model}
        for model in (m for m in models if is_model(m)):
            if model.name not in serialized:
                found.append(
                    finding(
                        "api.model-without-serializer",
                        f"{base}/serializers.py",
                        f"model {model.name} has no serializer",
                        app=app,
                        model=model.name,
                    )
                )
        if views is None:
            continue
        viewsets = [v for v in views if is_viewset(v)]
        served_models = {v.queryset_model for v in viewsets if v.queryset_model}
        served_serializers = {
            v.serializer_class for v in viewsets if v.serializer_class
        }
        for serializer in serializers:
            if serializer.meta_model is None:
                continue
            if (
                serializer.name not in served_serializers
                and serializer.meta_model not in served_models
            ):
                found.append(
                    finding(
                        "api.serializer-without-viewset",
                        f"{base}/views.py",
                        f"serializer {serializer.name} has no viewset",
                        app=app,
                        model=serializer.meta_model,
                    )
                )
    return found
