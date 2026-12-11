Aronnax Installation
====================

Aronnax is a Python wrapper built on top of a compiled `NEMO <https://forge.nemo-ocean.eu/nemo/nemo/-/releases>`_ v5.0.1 configuration.
Installation means two things: preparing an environment where NEMO can be compiled, then building the Aronnax package.

We recommend installation **From Container** for quickstart: the environment is
provided ready-to-use, you only compile your NEMO configuration in it. Advanced users may
follow the **From Sources** section to build this environment natively, for instance on an
HPC machine.



.. _install-from-container:

From Container
--------------

We provide `Apptainer <https://apptainer.org/>`_ (formerly Singularity) images containing all
the dependencies of Aronnax and a ready-to-use Python environment. You only
need to bring a NEMO copy, and install Aronnax.


**Apptainer on Linux**

.. code-block:: bash

   # For Ubuntu
   sudo apt update && sudo apt install -y software-properties-common
   sudo add-apt-repository -y ppa:apptainer/ppa
   sudo apt update && sudo apt install -y apptainer

   # For amd64 Debian
   sudo apt update && sudo apt install -y wget
   cd /tmp
   wget https://github.com/apptainer/apptainer/releases/download/v1.4.3/apptainer_1.4.3_amd64.deb
   sudo apt install -y ./apptainer_1.4.3_amd64.deb

.. warning::

   For other Linux distributions, please refer to the
   `Apptainer installation guide <https://github.com/apptainer/apptainer/blob/main/INSTALL.md>`_.

**Apptainer on macOS**

Apptainer is not available natively on macOS. The common workaround is to run it inside a
Linux virtual machine managed by `LIMA <https://lima-vm.io/>`_ (LInux Virtual Machines):

.. code-block:: bash

   brew install qemu lima # Install with brew
   port install qemu lima # Install with macports

   # Create a Linux VM with Apptainer
   limactl start template://apptainer
   limactl shell apptainer
   # IMPORTANT: type 'cd' to go in VM home, 'pwd' should return '/home/<your_name>.linux'
   cd


**Enter the container**

Once Apptainer is installed or you are running inside the virtual machine, download and start the container:

.. code-block:: bash

    # Get your hardware architecture
    uname -m
    #  aarch64 --> arm64
    #  x86_64  --> amd64
    ARCH=arm64

    # Download image
    wget https://github.com/morays-community/morays-doc/releases/download/containers/morays_env_${ARCH}.sif

    # Run: should print " >>>> Welcome in Morays environment ! <<<< "
    apptainer run --writable-tmpfs --bind $(pwd):/home/jdoe/to_host morays_env_${ARCH}.sif



**Compile your NEMO configuration**

The container provides the full toolchain. Get a copy of
`NEMO v5.0.1 <https://forge.nemo-ocean.eu/nemo/nemo/-/releases>`_ and set up your configuration following the `NEMO standard procedure <https://sites.nemo-ocean.io/user-guide/install.html>`_. For the test case shipped with Aronnax, the whole preparation reduces to:

.. code-block:: bash

   # Inside the container
   cd ~/to_host
   
   # get a copy of Aronnax
   git clone --branch v0.5.x https://github.com/IGE-OPERA/Aronnax.git
   
   # get a copy of NEMO
   git clone --branch 5.0.1 https://forge.nemo-ocean.eu/nemo/nemo.git nemo_v5.0.1
   
   # deploy test case
   cd nemo_v5.0.1/cfgs
   cp -r ~/to_host/Aronnax/tests/C1D_PAPA32 .
   cd C1D_PAPA32
   ./deploy.sh

Deployment copies an architecture file that is pre-filled for the
container, then compiles the NEMO configuration and prepares the execution directory used by the :doc:`tutorial <tutorial>`.


**Install Aronnax**

Once NEMO is compiled, install the Aronnax package and link it with the NEMO configuration:

.. code-block:: bash

   cd ~/to_host/Aronnax
   NEMO_BLD=/home/jdoe/to_host/nemo_v5.0.1/cfgs/C1D_PAPA32  pip install .

.. note::

   ``NEMO_BLD`` tells the build where the compiled NEMO configuration lives: the build
   reuses its objects and flags to compile the NEMO core as a shared library,
   and to build the Python binding around it. If unset, it defaults
   to the parent directory of the Aronnax clone.

.. _install-from-sources:



From Sources
------------

As a Python package, installing Aronnax itself is straightforward. However, some
dependencies are low-level libraries that need to be compiled beforehand with position
independent code. Below, we summarize the steps to build them.

Please make sure that the following requisites are installed on your system:

- Fortran / C compilers
- MPI implementation, such as `OpenMPI <https://www.open-mpi.org/>`_
- `HDF5 <https://support.hdfgroup.org/hdf5/>`_ compiled in parallel and shared mode
- `netCDF-C <https://www.unidata.ucar.edu/software/netcdf/>`_ (>= 4.7.3) and
  netCDF-Fortran (>= 4.5.2), compiled as shared libraries against HDF5
- Python (>= 3.10)

**Position independent XIOS**

Get a copy of XIOS, here XIOS2:

.. code-block:: bash

    # Clone XIOS2
    git clone -b XIOS2 https://gitlab.in2p3.fr/ipsl/projets/xios-projects/xios.git XIOS2
    cd XIOS2

Edit your ``arch-<YOUR_MACHINE>.path`` file according to your software environment and to make C and Fortran compilers produce position independent code:

.. code-block:: bash

   cat XIOS2/arch/arch-<YOUR_ARCH>.fcm
     %CCOMPILER      mpicc -fPIC
     %FCOMPILER      mpif90 -fPIC

   # Compile
   cd XIOS2
   ./make_xios --full --prod --arch <YOUR_ARCH> --job <N>


For more details, see `XIOS documentation <https://forge.ipsl.jussieu.fr/ioserver/wiki/documentation>`_.


**NEMO v5.0.1**

Get a copy of `NEMO v5.0.1 <https://forge.nemo-ocean.eu/nemo/nemo/-/releases>`_ and set up
your configuration following the `NEMO standard procedure <https://sites.nemo-ocean.io/user-guide/install.html>`_.
Compile the configuration with position independent code enabled in the architecture file:

.. code-block:: bash

   cat nemo_v5.0.1/arch/arch-NEMO.fcm
     %FCFLAGS      -fPIC # ... ...

   cd nemo_v5.0.1
   ./makenemo -m <YOUR_ARCH> -r <REF_CONFIG> -n <YOUR_CONFIG>

.. note::

   The ``-fPIC`` flags shown above are the GNU compiler spelling of position-independent
   code. The exact flag depends on your compiler suite: Intel ``ifx``/``icc`` also use
   ``-fPIC``, NVIDIA HPC compilers use ``-fpic``, and Cray compilers produce position
   independent code by default. 

Then, follow the same **Install Aronnax** and **Check your installation** steps as in the
:ref:`From Container <install-from-container>` section. The package installation is
identical once your NEMO configuration is compiled.



.. _install-check:

Check your installation
-----------------------

Wherever you installed Aronnax, importing the package loads the compiled NEMO library and
echoes the configuration it was built against:

.. code-block:: bash

   python3 -c "import Aronnax"
   #> Aronnax built on NEMO config /home/jdoe/to_host/nemo_v5.0.1/cfgs/C1D_PAPA32

If this prints without error, your installation is ready. Running your first ocean model is
the subject of the :doc:`tutorial <tutorial>`.



.. _install-reinstall:

Reinstalling for another configuration
--------------------------------------

A single Aronnax installation is bound to a single NEMO configuration. Several configurations cannot coexist in the same Python environment. Aronnax must be reinstalled every time you move to another configuration:

.. code-block:: bash

   NEMO_BLD=/path/to/nemo_v5.0.1/cfgs/<ANOTHER_CONFIG> pip install .

   # or for clean uninstall
   cd /path/to/Aronnax/src
   make clean




.. _install-troubleshooting:

Troubleshooting
---------------

- **``NEMO config <...> does not exist or has not been compiled``** at install time —
  ``NEMO_BLD`` does not point to a compiled configuration directory. Check that
  ``$NEMO_BLD/BLD/arch_nemo.fcm`` exists, i.e. that ``makenemo`` completed for this
  configuration.
- **Relocation or "undefined symbol" errors** when importing Aronnax — a dependency was
  compiled without position-independent code. Rebuild XIOS and your NEMO configuration
  with the flags shown above.
- **``libnetcdf.so`` / ``libnetcdff.so`` / ``libhdf5.so`` not found** at import — the
  netCDF and HDF5 libraries were not built as shared libraries, or are not in the loader
  path. Rebuild them with ``--enable-shared`` (and ``--enable-parallel`` for HDF5), and
  extend ``LD_LIBRARY_PATH`` if needed.
- **MPI errors or hangs** when running — Aronnax must be built and run with the same MPI
  implementation. The Morays container ships OpenMPI; do not mix it with another
  implementation built on the same machine. Conflicts also easily appear in conda
  environments, between a system-linked MPI distribution and the MPI that conda's mpi4py
  was built against; prefer a virtual Python environment in these situations.
- **``Requirement already satisfied`` when reinstalling** for another configuration —
  pip recognizes the same package version and skips the build. Add ``--force-reinstall``
  to the ``pip install`` command, or uninstall Aronnax first.
