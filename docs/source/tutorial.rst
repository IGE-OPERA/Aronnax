.. _tutorial:

Aronnax Tutorial
================

The tutorials build up progressively on the C1D_PAPA32 test case deployed during
:doc:`installation <install>`. Each page is a runnable session: type the
commands in a Python interpreter started from the run directory.

.. toctree::
   :hidden:
   :maxdepth: 1

   tutorial_first_steps
   tutorial_fields
   tutorial_restarts
   tutorial_full_scale

First steps
   **Run NEMO from Python:** import the
   package, create the NEMO driver, advance the simulation and inspect the run
   directory.

   :doc:`tutorial_first_steps`

Fields
   **Observe the model while it computes:** monitoring and snapshot views of the
   NEMO fields, read and modify fields, failure scenario.

   :doc:`tutorial_fields`

Restarts and forks
   **Chain runs into long simulations:** write restarts, chain segments
   explicitly or automatically, start from past segments and fork experiment
   trees.

   :doc:`tutorial_restarts`

Full-scale configurations
   **Deploy real configurations:** DINO and climatological ORCA1
   configurations step by step, run NEMO on several MPI processes and
   HPC submission templates.

   :doc:`tutorial_full_scale`
