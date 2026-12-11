Why Aronnax
===========

NEMO classical workflow is a
one-way street: edit the namelists, submit the run, wait for it to finish,
post-process the output files. In between, the running simulation stays
out of reach of the Python environment.


Where the workflow gets tight
-----------------------------

This one-way street is felt in some situations:

- **Analyzing while it computes.** Inspecting what the model is doing
  between two output files means waiting for the run to end, then
  post-processing.
- **Coupling with Python tools.** Feeding a machine-learning
  parameterization, an online diagnostic or any Python tool into the run
  means rewriting it in Fortran, exchanging files at run time, or leveraging middlewares.


.. note::

   **The idea is to expose the NEMO time loop to Python**, following the approach of `McGibbon et al. 2021 <https://doi.org/10.5194/gmd-14-4401-2021>`_. The Fortran core stays exactly as it is, but the Python environment gains control at the granularity of an advance: run, inspect, modify, branch, repeat — through a modern Python interface.


What it is good for
-------------------

Online monitoring
    Return a live view on a model variable to observe
    the state while it computes, without a post-processing round trip.

Online interventions
    Perturb a field or apply a Python function to the NEMO fields on
    the fly.

Experiment trees
    Navigate the simulation tree: long simulations are
    explicit chains of segments, each continuing or branching the
    previous one. Rewind to any past segment, and resume or fork the run.

Teaching and onboarding
    New generations of scientists can pick up ocean modeling in Python
    rather than through namelists and batch scripts.

Debugging
    Stop at the state of a failed run, inspect the variables,
    and isolate execution or science-related bugs interactively.

A bridge to the Python world
    The running model meets the Python ecosystem without file
    plumbing or middlewares.


.. important::

    Aronnax is a **wrapper around NEMO v5.0.1, not a reimplementation**.
    The physics and the numerics are untouched: it is the same model,
    piloted interactively.

    It is designed as an **add-on to a classical NEMO setup**. You
    bring a standard NEMO configuration, compiled exactly as usual, and the
    Aronnax installation brings additional material to compile NEMO as a shared library
    that makes it callable from Python.

