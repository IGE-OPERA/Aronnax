.. _tutorial-full-scale:

Full-scale configurations
=========================

The previous tutorials ran a water column on a single MPI process. This
page deploys two off-the-shelf full-scale configurations: the idealized
**DINO** sector model and the climatological **ORCA1** global configuration,
and runs NEMO on several MPI processes.



Deploy DINO
-----------

`DINO <https://github.com/vopikamm/DINO>`_ is an idealized Atlantic sector
configuration, used as a testbed for mesoscale eddy parameterizations. Starting from
the NEMO v5.0.1 copy of the :doc:`installation <install>`:

.. code-block:: bash

   # Clone DINO in the NEMO tests folder
   git clone -b DINO_5.0.1 https://github.com/vopikamm/DINO.git   ~/to_host/nemo_v5.0.1/tests/DINO

   # Register the configuration
   echo "DINO  OCE" >> ~/to_host/nemo_v5.0.1/tests/demo_cfgs.txt

   # Compile with the arch file provided by the C1D_PAPA32 test case or your own
   cd ~/to_host/nemo_v5.0.1
   ./makenemo -n 'DINO' -a 'DINO' -m 'C1D_PAPA32_GCC' -j 4


.. warning::

   The XIOS server mode is not supported by the Aronnax backend yet. In ``tests/DINO/EXP00/iodef.xml``, set the
   ``using_server`` variable to ``false``.
   

Install Aronnax against the compiled configuration and run it on two MPI
processes:

.. code-block:: bash

   cd ~/to_host/Aronnax
   NEMO_BLD=~/to_host/nemo_v5.0.1/tests/DINO pip install .

   cd ~/to_host/nemo_v5.0.1/tests/DINO/EXP00
   python3

.. code-block:: python

   import Aronnax

   solver = Aronnax.NEMO(config="DINO_RUN", nproc=2)
   solver.start()
   solver.advance(days=1)
   solver.finish()


You can open another terminal and run ``top`` during ``advance()``. You will see the two Python worker processes at work, steered from a single Python session.



Hybrid DINO-ML with Aronnax
~~~~~~~~~~~~~~~~~~~~~~~~~~~

The script below is a template for online calls of a machine learning model
during the simulation, without any modification of the NEMO solution. It is of course under-optimal, since after each
``advance()`` the velocity fields and their masks are pulled chunk by chunk
and processed one by one by the master process.

.. code-block:: python

    import ml_models
    import Aronnax

    ntask = 3
    nday = 3

    # start NEMO
    solver = Aronnax.NEMO(config="DINO.ML", nproc=ntask, verbose=False)
    solver.start()

    # define fields
    u = solver.field('u')
    v = solver.field('v')
    umask = solver.field('umask', save=True)   # 'umask' must be added to the field dictionary
    vmask = solver.field('vmask', save=True)

    # Simulate 1 day - get velocities and send to NN for each chunk - repeat
    for _ in range(nday):
        solver.advance(days=1)
        for chunk in range(ntask):
            fu, fv = ml_models.cnn(u[chunk],v[chunk],umask[chunk],vmask[chunk])

    # finalize
    solver.finish()



Deploy climatological ORCA1
---------------------------

The `climatological ORCA1 <https://github.com/alexis-barge/ORCA1>`_ is a 1°
global circulation configuration, with initial conditions from the
`Gouretski, 2019 <https://www.wdc-climate.de/ui/entry?acronym=WAGHC_V1.0>`_ Argo-WOCE climatology
and `COREv2 normal year <https://data1.gfdl.noaa.gov/nomads/forms/core/COREv2/CNYF_v2.html>`_ forcing.
More details about the scientific context of the configuration can be found in this `paper <https://agupubs.onlinelibrary.wiley.com/doi/full/10.1029/2024MS004824>`_.


.. code-block:: bash

   # Clone ORCA1 in the NEMO config directory
   git clone https://github.com/alexis-barge/ORCA1.git  ~/to_host/nemo_v5.0.1/cfgs/ORCA1

   # Build (downloads the inputs and forcing files)
   cd ~/to_host/nemo_v5.0.1/cfgs/ORCA1
   ./deploy.sh


.. warning::

   If you are not using the Morays container, adapt the template arch file ``arch-ORCA1_GCC.fcm`` before running
   ``deploy.sh`` with same key ingredients as in the :doc:`installation <install>`.


Install Aronnax against it:

.. code-block:: bash

   cd ~/to_host/Aronnax
   NEMO_BLD=~/to_host/nemo_v5.0.1/cfgs/ORCA1 pip install . --force-reinstall


The use of Aronnax is the same as in the previous tutorials, from the
``~/to_host/nemo_v5.0.1/cfgs/ORCA1/EXP00/RUN_DEFAULT`` execution directory:

.. code-block:: python

   import Aronnax

   solver = Aronnax.NEMO(config="ORCA1_RUN", nproc=4)
   solver.start()
   solver.advance(years=1)
   solver.finish(write_restart=True)


On HPC centers
--------------

With ``nproc`` greater than one, Aronnax launches the workers with ``mpirun``, or ``srun`` when running under SLURM. The container route and the
position-independent compilation requirements apply on HPC centers as well.


**Job script**

You can write Aronnax instructions in a Python script and call it from the SLURM submission script.
Below is a template for the `IDRIS JeanZay <http://www.idris.fr/en/docs/jean-zay/nouvel-utilisateur/>`_ HPC center with large memory for the master:

.. code-block:: bash


    #!/bin/ksh
    ######################
    ## JEANZAY IDRIS ##
    ######################
    #SBATCH --job-name=pyORCA1
    #SBATCH --output=pyORCA1.out
    #SBATCH --error=pyORCA1.out
    #SBATCH --ntasks=10
    #SBATCH --cpus-per-task=2
    #SBATCH --hint=nomultithread
    #SBATCH --time=00:10:00
    #SBATCH --exclusive
    #SBATCH --account=<account>@cpu

    # Load Environment
    source ~/.bash_profile

    module purge
    module load pytorch-gpu/py3/2.2.0
    module load netcdf-c/4.7.4-mpi-cuda
    module load netcdf-fortran/4.5.3-mpi-cuda
    module load hdf5/1.12.0-mpi-cuda

    # main Aronnax script (nproc within NEMO object)
    time python3 ./main_aronnax.py



**Interactive job**

For a HPC use of Aronnax in a Python interpreter, the resources must be interactively allocated. Here is the template command for JeanZay CPU partition:

.. code-block:: bash

    salloc --ntasks=4 --partition=cpu_p1 --hint=nomultithread --time=00:30:00 -A <account>@cpu bash


