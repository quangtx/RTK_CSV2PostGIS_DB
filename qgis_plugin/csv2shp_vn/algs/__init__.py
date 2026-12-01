# -*- coding: utf-8 -*-
"""Cac thuat toan Processing cua plugin."""
from .analyze import AnalyzeAlgorithm
from .topoints import CsvToPointsAlgorithm
from .meridian import SolveMeridianAlgorithm
from .registercrs import RegisterCrsAlgorithm

ALGORITHMS = [AnalyzeAlgorithm, CsvToPointsAlgorithm, SolveMeridianAlgorithm,
              RegisterCrsAlgorithm]

__all__ = ["ALGORITHMS", "AnalyzeAlgorithm", "CsvToPointsAlgorithm",
           "SolveMeridianAlgorithm", "RegisterCrsAlgorithm"]
