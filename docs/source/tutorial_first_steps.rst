.. _tutorial-first-steps:

First steps
===========

This tutorial starts from a completed :doc:`installation <install>` with a compiled C1D_PAPA32 NEMO v5.0.1 configuration and the installed Aronnax package. First move to the run directory and open a Python session (or a notebook):

.. code-block:: bash

   cd ~/to_host/nemo_v5.0.1/cfgs/C1D_PAPA32/EXP00/RUN
   python3



Import the package
------------------

.. code-block:: python

   import Aronnax

   Aronnax built on NEMO config /home/jdoe/to_host/nemo_v5.0.1/cfgs/C1D_PAPA32

Importing Aronnax echoes the NEMO configuration the package was built against.
This is your first check that you are talking to the right code. If the line
prints without error, you are ready to go.


Create the driver
-----------------

.. code-block:: python

   solver = Aronnax.NEMO(config="C1D_PAPA32_TEST", nproc=1, verbose=False)

The ``NEMO`` object steers the whole simulation from the Python main process (master).
It reads the namelists of the run directory, prepares a run segment labeled ``C1D_PAPA32_TEST.seg00``,
and holds the connection to the NEMO subprocess (worker) that will execute the model.
``nproc`` is the number of MPI processes the model runs on. The C1D_PAPA32 water
column needs one.

The ``C1D_PAPA32_TEST.seg00`` directory has also been created and will contain results and control files when the segment is finished.


.. note::

   ``verbose=False`` silences the worker logs on screen. The NEMO log
   always lands in ``ocean.output``.

Run the model
-------------

.. code-block:: python

   solver.start()
   solver.is_running()

   True

The workers are up and NEMO is initialized. Now advance the model through time. One iteration is the default behavior, or
you can set whole durations (iterations, days, months, years, mixed):

.. code-block:: python

   solver.advance()          # one iteration
   solver.advance(ite=10)    # ten iterations
   solver.advance(days=10)   # ten simulated days
   solver.advance(months=2, years=0.2)

   solver.run.format_date()

   '00y04m21d'

``format_date()`` tells you where you are in simulated time. Durations are
converted to iterations using the time step of your namelist (1800 s for
C1D_PAPA32).

.. note::

   The duration convention is the same everywhere in Aronnax: one month
   counts 31 days, one year counts 365 days.



Finish the run
--------------

.. code-block:: python

   solver.finish()

The workers shut down and NEMO terminates cleanly. The run directory now holds the results of this
first segment:

.. code-block:: bash

   ls C1D_PAPA32_TEST.seg00

   C1D_PAPA32_TEST.seg00_1d_20100615_20780720_grid_T.nc
   C1D_PAPA32_TEST.seg00_1d_20100615_20780720_grid_U.nc
   C1D_PAPA32_TEST.seg00_1d_20100615_20780720_grid_V.nc
   C1D_PAPA32_TEST.seg00_1d_20100615_20780720_grid_W.nc
   namelist_cfg.C1D_PAPA32_TEST.seg00
   namelist_ref.C1D_PAPA32_TEST.seg00
   namelist_ice_cfg.C1D_PAPA32_TEST.seg00
   namelist_ice_ref.C1D_PAPA32_TEST.seg00
   ocean.output.C1D_PAPA32_TEST.seg00

The NetCDF files containing the results are there, together with the namelists
and log snapshots of the segment and everything needed to reproduce the run.


What next?
----------

You only watched the model compute. The next tutorial, :ref:`tutorial-fields`,
opens the field API: observe the fields while the model runs, and modify them.
