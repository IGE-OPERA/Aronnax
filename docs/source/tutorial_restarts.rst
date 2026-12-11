.. _tutorial-restarts:

Restarts and forks
==================

This tutorial runs on the same C1D_PAPA32 configuration as
:ref:`tutorial-fields` and in the same run directory.

.. code-block:: python

   solver = Aronnax.NEMO(config="C1D_PAPA32_TEST", nproc=1, verbose=False)

The run directories of the previous tutorials already hold their results.
Aronnax protects them. The new segment gets a namesake suffix. Here ``C1D_PAPA32_TEST.seg00_namesake01``
since one namesake slot is already occupied by the ``.FAILED`` directory of the previous tutorial.



Write a restart
---------------

.. code-block:: python

   solver.start()
   solver.advance(months=1)
   solver.finish(write_restart=True)

``write_restart=True`` first advances NEMO to the next iteration at which it
writes restart files. They will be stored in the current segment directory.



Chain segments
--------------

Long simulations are chains of segments, each one resuming from the restart of the
previous.

.. code-block:: python

   solver.set_next_run()

A new run directory ``C1D_PAPA32_TEST.seg01`` is prepared. It is the next segment
of the chain:

.. code-block:: python

   solver.start()

The new segment starts where the previous one (``C1D_PAPA32_TEST.seg00_namesake01``) stopped. The iteration counter
and the calendar date carry over from the restart files, while the segment's
own elapsed-time counter starts anew. Driver status shows both:

.. code-block:: python

   print(solver)

   Run C1D_PAPA32_TEST.seg01: ONLINE - OK



Chain automatically
-------------------

.. code-block:: python

   solver.advance(months=2)
   solver.restart()

``restart()`` performs the whole chain step in one call. It finishes the
current segment, writes its restart, prepares the next segment and starts it.
The chain is now explicit on disk:

.. code-block:: bash

   ls -d C1D_PAPA32_TEST*

The chain grows next to the earlier directories, each new segment having taken the next free name. Close the last segment to stop the workers:

.. code-block:: python

   solver.finish()


Start from a past segment
-------------------------

Any segment holding a restart file can start a new simulation:

.. code-block:: python

   solver = Aronnax.NEMO(config="C1D_PAPA32_FORK_A", nproc=1, verbose=False)
   solver.run_from("C1D_PAPA32_TEST.seg01")
   solver.start()
   solver.advance(days=20, write_restart=True)
   solver.finish()

The new branch ``C1D_PAPA32_FORK_A.seg00`` starts from the state of
``C1D_PAPA32_TEST.seg01``. This is a rewind of the simulation. The starting segment
is untouched and you can start from it again later.

.. note::

   ``run_from`` also accepts a run directory without restart file: the new
   simulation then starts from scratch, at the first iteration.


Fork an experiment
------------------

To compare scenarios, give each branch its own experiment name:

.. code-block:: python

   solver.run_from("C1D_PAPA32_TEST.seg00_namesake01", fork="C1D_PAPA32_FORK_B")
   solver.start()
   solver.advance(days=20, write_restart=True)
   solver.finish()

``fork=`` creates segment ``C1D_PAPA32_FORK_B.seg00``, a new branch of the simulation
tree starting from the chosen segment, and an earlier point than the ``FORK_A``
branch. The original chain is untouched and both branches coexist. Failures are part of the tree too,
as seen in :ref:`tutorial-fields`. Failed runs are never restarted
automatically. They are kept under their ``.FAILED`` name, while every
segment closed on a restart file remains a valid starting point.


What next?
----------

From a toy water column to the global ocean:
:ref:`tutorial-full-scale` deploys the DINO and climatological ORCA1
configurations, runs NEMO on several MPI processes and covers HPC specifics.
