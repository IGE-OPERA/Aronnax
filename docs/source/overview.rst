Overview
========

.. epigraph::

   As **Prof. Pierre Aronnax** journeyed with Captain Nemo in "Twenty
   Thousand Leagues Under the Sea" uncovering the ocean, this project
   carries the NEMO ocean model into the world of Python.

**Aronnax** is a Python wrapper for the ocean General Circulation Model
`NEMO <https://forge.nemo-ocean.eu/nemo/nemo/-/releases>`_ v5.0.1. A master
Python process steers NEMO and exposes the Fortran main loop to the Python environment,
and the fields it computes are readable and writable
from Python between two calls.

.. important::

   For now, Aronnax has only been developed and tested with NEMO
   configurations compiled on the **OCE** dynamic core and the **ICE**
   module. There is no guarantee for now that NEMO configurations compiled
   on other modules would work with Aronnax. The project is under active
   development.


Where to go next
----------------

- :doc:`Installation <install>` — container or sources, and the
  per-configuration add-on.
- :doc:`Concepts <concept>` — motivation, the objects, the architecture.
- :doc:`Tutorial <tutorial>` — from a first water column to full-scale
  configurations.
- :doc:`API <modules>` — the full interface of the package.
