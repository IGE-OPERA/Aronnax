Objects
=======

Aronnax pilots NEMO through a small set of objects, which are introduced on this page.
The aim is to describe their roles and functionalities. See the :doc:`API <modules>` and the :doc:`tutorial` for coding examples.

A note on vocabulary first, since these words come back throughout the
documentation:

- A **worker** is a Python process that loads the NEMO library
  and computes on a share of the model grid. There is one independent worker per
  NEMO processor, all are MPI-connected.

- A **master process** is the Python process that sends commands to the
  workers. It steers the whole simulation, and survives the workers if
  the NEMO run crashes.

- A **segment** is one piece of a long simulation: it starts from the
  namelists or a restart file, runs for a while, and is dumped to its
  own directory when it ends.
  
- A **chunk** is the piece of a model variable held by one worker:
  a field is the union of its chunks, one per worker.

The driver
----------

The driver :class:`~Aronnax.driver.NEMO` is the single point of contact with the model. It owns the simulation lifecycle,
launches the workers, runs the time loop, terminates and dumps, tracks the current segment,
the registered fields and the error state. Everything you do goes through it.

The segment
-----------

Each segment is a :class:`~Aronnax.simulation.Run` object, characterized by its label
and directory, its namelists, its position in the time loop (current
iteration, simulated time, dates) and the restart files it produces.
The segment is the **unit of persistence**: what gets dumped on disk,
resumed later on, or forked towards a new configuration. Failed
segments are preserved rather than erased: the directory is renamed
with a ``.FAILED`` suffix, and its label is protected so a later run
with the same name becomes a *namesake* instead of overwriting it.

.. code-block:: text


    NEMO_CFG.seg00  ----------->  NEMO_CFG.seg01  ----------->  NEMO_CFG.seg02
          |                             |
          | rewind + fork               | fork
          |                             |
          v                             v
    TWIN_CFG.seg00                FORK_CFG.seg00 --x  run failed
    TWIN_CFG.seg01                      |
         ...                            v
                                  FORK_CFG.seg00.FAILED
                                        |
                                        | same configuration relaunched
                                        v
                                  FORK_CFG.seg00_namesake00 ---> ...



The field
---------

The driver can return a :class:`~Aronnax.field.DistributedField` on demand:
a live view on one model variable, split into chunks across the workers.
Chunks are accessed by rank through the ``field[rank]`` syntax, where
the rank runs over the workers (from ``0`` to ``nproc-1``, one chunk per
processor launched).

The name to pass to the driver to obtain a field is not free: each name is bound to an
actual NEMO array in a field dictionary (``field_dict.h90``, see below). NEMO carries too many fields to expose them
all, so the dictionary declares the most commonly used ones by default. It can
be edited, which leaves the freedom to expose any additional field. Here, the key ``u``
is bound to the array ``uu``, which holds the zonal velocity.


.. image:: images/field_dict.png
    :width: 300px
    :align: center
    
|


Two flavors coexist: the **monitoring fields** are refreshed
after advancement of the time loop and follow the model state; and the **Snapshot fields** keep their content in worker memory, frozen until you explicitly reload them.


The engine structure
--------------------

Aronnax relies on a **master-workers** architecture.
The **master process** is the Python process running your session:
the single process that steers the simulation. The **workers** are
the NEMO processes, one per processor. The master launches
the workers and supervises them through an internal backend carrying orders as JSON commands. Each command makes the worker execute
the compiled NEMO library:


.. image:: images/aronnax_architecture.png
    :width: 700px
    :align: center
    
|


This split has several practical consequences:

- **One script drives any number of processors.** The simulation may
  run on several MPI processes, but you steer all of them from the
  single master Python session.
- **The master outlives the workers.** If the NEMO simulation crashes,
  the workers die with it — but the master process survives. It keeps
  track of the current segment and its state, which makes it possible
  to figure out what happened, and to carry on with the simulation
  tree.



Three memories
--------------

A concept worth having in mind is that a field may exist in three different memories.

1. The **Fortran core memory**, inside each worker: the NEMO state
   itself.
2. The **worker memory**: when a field is read, each worker pulls a
   copy of its chunk out of the Fortran memory to the Python memory.
   This is where frozen fields are kept across advances.
3. The **master memory**: accessing ``field[rank]`` brings one chunk
   into the master process, as a NumPy array. This is what you
   actually manipulate from Python.

The consequences are simple:

- **Reads return copies.** A monitoring field is refreshed after each
  loop advancement, a frozen field stays frozen until you reload it.
- **Writes go through.** ``field[rank] = value`` sends the new chunk
  to the target worker, which writes it directly into the Fortran
  core — the next iterations use it.
- The rest of the field API is the management of the intermediate copies: push a stored
  copy back into the model, run a Python function on the workers'
  chunks, release worker memory.

.. warning::

    Every chunk you access lands in the master process memory.
    Keeping references to many chunks or to many fields on large
    grids can fill the master memory.


