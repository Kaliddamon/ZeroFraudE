"""
src/experiment_lab/errors.py
============================
Excepciones propias del laboratorio de experimentacion.

Se mantienen separadas de las excepciones del pipeline productivo para que
un fallo del laboratorio nunca se confunda con un fallo de inferencia.
"""

from __future__ import annotations


class LabError(RuntimeError):
    """Error base del laboratorio de experimentacion."""


class ConfigError(LabError, ValueError):
    """Configuracion de experimento invalida."""


class GuardError(LabError):
    """Violacion de una regla de proteccion (rutas, artefactos, test set)."""


class TestSplitAccessError(GuardError):
    """Intento de acceder al test set sin la autorizacion explicita requerida."""

    __test__ = False  # evita que pytest intente recolectar la excepcion


class RunExistsError(LabError):
    """El directorio de una corrida ya existe y no se permite sobrescribir."""


class NotFittedError(LabError):
    """Se intento transformar sin haber ajustado el bundle de features."""
