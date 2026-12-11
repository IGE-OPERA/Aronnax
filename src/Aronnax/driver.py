"""
driver.py - This module contains the Python driver for the NEMO ocean model.

* Copyright (c) 2025 IGE-OPERA-OCEAN
    Aronnax is released under CecILL License
    See the `LICENSE <https://github.com/IGE-OPERA/Aronnax/blob/main/LICENSE>`_ file for details.

"""
# Aronnax modules
from .backend import MPIBackend
from .field import DistributedField
from .simulation import Run 

__all__ = ['NEMO']

class NEMO: 
    """
    A ``NEMO`` object supervises the whole life cycle of a NEMO simulation
    from Python: it launches the model workers, tracks the current run
    segment, advances the time loop, exposes model fields for observation
    and modification, and handles restarts. A minimal session reads::

        import Aronnax

        nemo = Aronnax.NEMO(config="MY_NEMO_CFG")
        nemo.start()
        nemo.advance(days=10)
        nemo.finish()

    Long simulations are handled as explicit chains of runs (segments):
    :meth:`restart` terminates the current segment on a restart file and
    seamlessly launches the next one, while :meth:`run_from` chains onto an
    existing segment or branches the simulation towards a new configuration
    with the ``fork`` argument.

    Each segment is materialized as a ``<label>.seg<NN>`` directory in the
    current working directory, where namelists, output files and restart
    files are dumped.

    Attributes
    ----------
    debug : bool
        Debug mode flag. When True, the driver does not terminate the run
        after a numerical failure, so that ``ocean.output`` logs can be
        inspected as-is. Debug mode is not supported in parallel
        (``nproc > 1``).
    fields : list of DistributedField
        Observation fields registered so far through :meth:`field`.
    run : Run
        Current run segment (first segment is ``<config>.seg00``).
    
    """
    def __init__(self, config="MY_NEMO_CFG", debug=False, nproc=1, verbose=True):
        """
        Create a NEMO driver.

        The model is not started at creation: workers are launched by
        :meth:`start`. The first run segment is labeled ``<config>.seg00``
        and its directory is created immediately in the current working
        directory (renamed as a ``_namesake`` if it already holds results
        from a previous session).

        Parameters
        ----------
        config : str, optional
            Name of the simulation. Used as prefix of the run labels, and to
            locate the namelists (``namelist_cfg``, ``namelist_ref``,
            ``namelist_ice_cfg``, ``namelist_ice_ref``) in the current
            working directory. Default is ``"MY_NEMO_CFG"``.
        debug : bool, optional
            Activate debug mode (see :attr:`debug`). Default is False.
        nproc : int, optional
            Number of MPI workers (NEMO processors) to launch with
            :meth:`start`. ``nproc=1`` runs a single sequential worker;
            ``nproc>1`` uses ``mpirun`` (or ``srun`` under SLURM).
            Default is 1.
        verbose : bool, optional
            If True, worker logs are redirected to the standard output,
            otherwise to a sink file. Default is True.
        
        """

        self._backend = MPIBackend(nproc=nproc, verbose=verbose)
        self._config = config
        self.debug = debug
        self._error = False
        self.fields = []
        self._segment = 0
        self.run = Run(self._config + ".seg0" + str(self._segment))


    def __del__(self):
        """ 
        Properly stops NEMO workers: finalizes the run and dumps its
        directory before the driver is garbage-collected.
        
        """
        self.finish()


    def __str__(self):
        """ 
        Return a one-screen status summary of the current run segment:
        label, ONLINE/OFFLINE state, error flag, current iteration,
        simulated time and calendar dates.
        
        """
        status = "ONLINE" if self.is_running() else "OFFLINE"
        err = " - OK " if not self._error else " - FAILED: check ocean.output logs"
        message = ( f"Run {self.run._label}: {status}{err}\n"
                    f"    - Current iteration: {self.run._ite}\n"
                    f"    - Simulated time: {self.run.format_date()}\n"
                    f"    - Current date: {self.run._date} from {self.run._date0}"
                  )
        return message


    def is_running(self):
        """ 
        Check whether the NEMO workers are currently running.

        Returns
        -------
        bool
            True if the worker processes launched by :meth:`start` are
            still alive, False otherwise.
        
        """
        return self._backend.process is not None


    def run_from(self, previous_run, fork=None):
        """ 
        Reconfigure the driver to start from an existing run directory.

        The current run segment is replaced by a new one, initialized from
        the namelists and restart files of ``previous_run``. Used to resume
        a past segment (possibly rewinding the simulation), or to branch it
        towards a new configuration with the ``fork`` argument.

        Parameters
        ----------
        previous_run : str
            Label of an existing run directory (e.g.
            ``"MY_NEMO_CFG.seg01"``). Its namelists and restart files
            become the starting point of the new segment.
        fork : str, optional
            If given, the simulation is branched: the new segments run under
            the new configuration name ``fork``, starting back from
            ``seg00``. The original run directories are left untouched,
            which allows running twin experiments from a common state.

        Notes
        -----
        Does nothing if the driver is running or in error state. If
        ``previous_run`` holds no restart files, it is silently skipped and
        the segment restarts cold from ``nn_it000 = 1``.

        """
        if not self._error and not self.is_running():
            
            if fork is not None:
                self._config = fork
                self._segment = 0
            
            self.run = Run(self._config + ".seg0" + str(self._segment))
            self.run.init_from(previous_run)


    def set_next_run(self):
        """ 
        Chain the simulation onto the next run segment.

        Increments the segment counter and reconfigures the driver to
        restart from the current run directory: the next segment
        (``<config>.seg<NN+1>``) starts where the current one stopped.
        Typically called after :meth:`finish` with ``write_restart=True``,
        and used internally by :meth:`restart`.

        Notes
        -----
        Does nothing if the driver is running or in error state.
        
        """
        if not self._error and not self.is_running():
            self._segment += 1
            self.run_from(self.run._label)


    def start(self):
        """ 
        Start NEMO: launch the workers and initialize the simulation.

        Resets the current run segment, writes its namelists into the run
        directory, then starts the NEMO workers (sequential or MPI
        depending on the ``nproc`` argument of the constructor) and
        initializes the time step counter. The run is then locked: its
        namelists cannot be modified until :meth:`finish` is called.

        Notes
        -----
        Does nothing if the workers are already running. Startup errors
        are printed on screen; the driver status is summarized at the end.
        
        """

        if not self.is_running():
            self.run.reset()
            self.run._write_all_nml()
            
            # NEMO workers
            try:
                self._backend.start_workers()
                self.run._ite, self.run._date = self._backend.init()
                self._error = False
                self.run._lock = True
            except Exception as e:
                print(e)

            # Print status
            print(self)


    def finish(self,write_restart=False):
        """ 
        Terminate the current run segment and dump its results.

        Optionally advances the time loop first so that NEMO writes its
        restart files, then finalizes and stops the NEMO workers. Finally,
        the run directory is filled with the segment namelists, the
        ``ocean.output`` log and all output NetCDF files. On error the
        directory is renamed with a ``.FAILED`` suffix.

        Parameters
        ----------
        write_restart : bool, optional
            If True, advance the simulation up to the next
            restart-writing iteration before terminating, so that the
            segment can be continued later on (see :meth:`restart` and
            :meth:`set_next_run`). Default is False.
        
        """

        if self.is_running():
            # write restart 
            if write_restart:
                self.advance(write_restart=write_restart)
       
            # stop workers
            try:
                self._backend.finalize()
            except Exception as e:
                print(e)
            self._backend.stop_workers()
        
        # dump run
        self.run.dump(self._error)
        self.run._lock = False


    def restart(self):
        """ 
        Restart NEMO on the next segment, continuing the simulation.

        Full automatic chaining, equivalent to::

            nemo.finish(write_restart=True)
            nemo.set_next_run()
            nemo.start()

        The current segment is terminated on a restart file, the driver is
        reconfigured to resume from that restart, and the workers are
        relaunched for the next segment (``<config>.seg<NN+1>``). The
        simulated time loop continues seamlessly across segments.

        Notes
        -----
        The new segment is only started if the previous one ended without
        error; otherwise the driver stays offline with the failed segment
        dumped as ``.FAILED``.
        
        """

        # terminate NEMO with dump
        self.finish(write_restart=True)

        # configure next run
        self.set_next_run()
        
        # reset NEMO
        if not self._error:
            self.start()


    def advance(self, ite=0, years=0, months=0, days=0, write_restart=False):
        """ 
        Advance the NEMO time loop.

        The simulation runs until the requested amount of model time has
        been computed, then hands control back to Python. The requested
        duration is expressed either as a number of iterations, or as an
        approximate calendar duration:

        - one day counts for 86400 seconds of simulated time,
        - one month counts for 31 days,
        - one year counts for 365 days.

        Durations are converted into simulated seconds, then divided by
        the model time step ``rn_Dt`` to obtain the number of iterations.
        Iterations and durations are cumulative. By default (all
        arguments zero), the simulation advances by a single iteration.

        Parameters
        ----------
        ite : int, optional
            Number of iterations to run. Default is 0.
        years : float, optional
            Number of years of simulated time. Default is 0.
        months : float, optional
            Number of months of simulated time. Default is 0.
        days : float, optional
            Number of days of simulated time. Default is 0.
        write_restart : bool, optional
            If True, the end iteration is adjusted to the nearest
            iteration at which NEMO writes its restart files, so the
            segment can be continued afterwards. Default is False.

        Notes
        -----
        Does nothing if the workers are offline. On numerical failure the
        driver switches to error state, the segment is terminated and
        dumped as ``.FAILED`` (unless in debug mode), and further calls to
        :meth:`advance` are ignored. Monitoring fields (see :meth:`field`)
        are automatically refreshed after the call, while frozen ones
        (``save=True``) keep their previous content.
        
        """

        
        if self.is_running() and not self._error:
            # number of iteration
            total_time = years*365.0*86400.0 + months*31.0*86400.0 + days*86400.0
            if total_time == 0.0 and ite == 0:
                total_ite = 1
            else:
                total_ite = int(ite) + int(total_time / self.run._step)
            final_ite = self.run._ite + total_ite - 1

            # adjust for restart
            if write_restart:
                final_ite = self.run.next_restart_ite(final_ite)
                total_ite = final_ite - self.run._ite + 1

            # compute
            try:
                info, date = self._backend.advance(self.run._ite, final_ite, int(write_restart))
            except Exception as e:
                print(e)
                info = 1

            # check status
            if info != 0:
                self._error = True
                self.finish() if not self.debug else None
            else:
                self.run._time += total_ite * self.run._step 
                self.run._ite += total_ite
                self.run._date = date

                # clear field memory
                for fld in self.fields:
                    fld.free() if not fld.save else None
            
        # print status
        print(self)
        if write_restart and self._error:
            print(f"    - Restart procedure aborted")
        elif write_restart:
            print(f"    - Restart procedure successful")


    def field(self,varname,save=False):
        """
        Create an observation field bound to a NEMO variable.

        The returned :class:`DistributedField` gives read and write access
        to the corresponding model variable, chunk by chunk (one chunk per
        worker). Two flavors coexist:

        - monitoring fields (default) are automatically refreshed at each
          :meth:`advance`, they follow the model state;
        - frozen fields (``save=True``) keep their content in worker
          memory across :meth:`advance` calls, until explicitly refreshed
          with :meth:`DistributedField.reload`.

        Parameters
        ----------
        varname : str
            Name of the NEMO variable to observe (e.g. ``"t"`` for
            temperature, ``"s"`` for salinity, ``"u"`` for zonal velocity).
        save : bool, optional
            If True, freeze the field content between :meth:`advance`
            calls. Default is False (monitoring).

        Returns
        -------
        DistributedField
            The new field, also registered in :attr:`fields`.

        Notes
        -----
        Must be called while the workers are running, otherwise returns
        None.
        
        """
        if self.is_running():
            self.fields.append( DistributedField(self._backend, varname, save) )
            return self.fields[-1]
