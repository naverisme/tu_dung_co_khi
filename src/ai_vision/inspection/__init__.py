"""Lazy compatibility exports; importing one adapter does not load every engine."""

from importlib import import_module

_MODULES = {
    "ColorDensityEvaluator": "color_density_evaluator",
    "ToolFeatureExtractor": "tool_feature_extractor",
    "TrayPokaYokeAuditor": "poka_yoke_auditor",
    "MatrixGridInspector": "matrix_grid_inspector",
    "TolerantContourComparator": "tolerant_contour_comparator",
    "FeedbackTier": "tolerant_contour_comparator",
}

__all__ = [
    "ColorDensityEvaluator",
    "ToolFeatureExtractor",
    "TrayPokaYokeAuditor",
    "MatrixGridInspector",
    "TolerantContourComparator",
    "FeedbackTier",
]


def __getattr__(name):
    if name not in _MODULES:
        raise AttributeError(name)
    value = getattr(import_module(f"{__name__}.{_MODULES[name]}"), name)
    globals()[name] = value
    return value

