'''Size-based rotation for nginx access logs.'''
from .rotate import RotationResult, rotate_directory, rotate_file

__all__ = ['RotationResult', 'rotate_directory', 'rotate_file']
__version__ = '0.1.0'
