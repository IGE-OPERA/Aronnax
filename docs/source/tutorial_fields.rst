.. _tutorial-fields:

Fields
======


This tutorial runs on the same C1D_PAPA32 configuration as
:ref:`tutorial-first-steps` and in the same run directory.

.. code-block:: python

   solver = Aronnax.NEMO(config="C1D_PAPA32_TEST", nproc=1, verbose=False)

The run directory of the first tutorial already holds its results. Aronnax
protects them instead of overwriting. The new segment gets a namesake suffix, here ``C1D_PAPA32_TEST.seg00_namesake00``.
The number grows with the session history.

.. code-block:: python

   solver.start()


Monitoring and snapshot
-----------------------

.. code-block:: python

   temp = solver.field('t')                   # monitoring
   temp_snap = solver.field('t', save=True)   # snapshot

A field is a Python object linked to a NEMO array, here the temperature.
The *monitoring* field (``temp``) is linked to the NEMO memory: every read reflects
its current state. A *snapshot* (``temp_snap``) is frozen at creation and
changes only when you tell it to.


Read the fields
---------------

.. code-block:: python

   temp[0][0, 0, 0]

``temp[rank]`` returns the chunk of worker ``rank`` as a plain NumPy array.
The configuration runs on a single worker, so ``[0]`` is the whole view. Push the model a
bit and watch the monitoring follow:

.. code-block:: python

   solver.advance(days=1)
   temp[0][0, 0, 0]       # moved with the model
   temp_snap[0][0, 0, 0]  # still the creation-time value

Reload a snapshot
-----------------

.. code-block:: python

   temp_snap.reload()

The snapshot synced with the model state at call time. From here on it is
frozen again.

Modify the fields
-----------------

A field is writable. Modify a single chunk directly by assigning a NumPy
array to it — the assigned array must have the same size as the chunk (here
``(5, 5, 32)``):

.. code-block:: python

   temp[0] = temp[0] + 0.5     # modify the rank 0 chunk only

For a whole-field transformation, applied worker by worker:

.. code-block:: python

   double = lambda x: x * 2
   temp.apply(double, [temp])   # every worker doubles its chunk of 't'

The transformation went **through** to the model: the next ``advance()``
starts from this doubled state.

.. note::

   With ``impose=False`` in ``apply()``, the result of the transformation stays in worker
   memory and the field turns frozen. Call ``impose()`` later to push it onto
   NEMO.


When the model fails
--------------------

Modifying the NEMO fields enough will eventually make the model diverge. Impose an
unphysical state and let it fail:

.. code-block:: python

   velo = solver.field('u')
   velo[0] = velo[0] * 1000.0     # currents a thousand times too fast
   solver.advance(months=2)

NEMO crashes. Aronnax detects it and switches the driver to error state.
The run directory is renamed with a ``.FAILED`` suffix and is kept.
Look at the NEMO log to see the error message:

.. code-block:: bash

   tail -n 40 *FAILED/ocean.output*

Start a fresh segment. Aronnax will not overwrite the failed results, it
creates a new namesake directory:

.. code-block:: python

   solver.start()

.. note::

   After a failure, ``advance()`` calls are ignored until a fresh ``start()``
   puts the workers back to work.


Working with new fields
-----------------------

Create fields linked to the T-points latitude ``gphit`` and longitude ``glamt`` coordinates:

.. code-block:: python

   lat = solver.field("glamt")
   phi = solver.field("gphit")


An error message appears because ``gphit`` key it not linked to any NEMO array in Aronnax source file ``field_dict.h90``.
Modify it to create the mapping between ``gphit`` key and the corresponding NEMO array:



.. code-block:: bash

    vi ~/to_host/Aronnax/src/c_bind/field_dict.h90

    # [...]
    field( "gphit" , gphit , notime )


The NEMO array for T-points latitude coordinates is in ``nemo_v5.0.1/src/OCE/DOM/dom_oce.F90``. It is defined on spatial dimensions only, so we need to specify ``notime`` in the dictionnary.
Resinstall Aronnax and re-start a Python session in C1D_PAPA32 directory:

.. code-block:: bash

    # Re-install
    cd ~/to_host/Aronnax
    NEMO_BLD=/home/jdoe/to_host/nemo_v5.0.1/cfgs/C1D_PAPA32  pip install .
    
    # Python session
    cd ~/to_host/nemo_v5.0.1/cfgs/C1D_PAPA32/EXP00/RUN
    python3
    

The latitude array is now accessible through a Aronnax Field object:


.. code-block :: python

    import Aronnax

    solver = Aronnax.NEMO(config="C1D_PAPA32_TEST", nproc=1, verbose=False)
    solver.start()
    
    lat = solver.field("glamt")
    phi = solver.field("gphit")
    
    lat[0][0,0,0]
    phi[0][0,0,0]



What next?
----------

:ref:`tutorial-restarts` chains segments into long simulations and branches
them into experiment trees: restarts, namesakes and forks.
