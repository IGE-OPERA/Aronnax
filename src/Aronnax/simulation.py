"""
simulation.py - This module contains the tools to represent one segment of a NEMO simulation.

* Copyright (c) 2025 IGE-OPERA-OCEAN
    Aronnax is released under CecILL License
    See the `LICENSE <https://github.com/IGE-OPERA/Aronnax/blob/main/LICENSE>`_ file for details.

"""
# external module
import f90nml
import glob
import shutil
import os

class Run:
    """
    A ``Run`` gathers everything that defines and records a simulation
    segment: its label and dumping directory, its namelists, the current
    state of the time loop (iteration, simulated time, dates), and the
    restart files it produces. Instances are managed by the
    :class:`~Aronnax.driver.NEMO` driver through the :attr:`run` attribute;
    users interact with them mostly through ``run`` introspection.

    Segments are materialized as ``<label>`` directories in the current
    working directory at :meth:`reset`, and filled at :meth:`dump`. If a
    directory with the same label already holds results (or a ``.FAILED``
    twin exists), the label is renamed ``<label>_namesake<NN>`` to preserve
    both.

    Attributes
    ----------
    _label : str
        Current label of the run segment; also the name of its dumping
        directory.
    _lock : bool
        While True (workers running), namelists and run configuration are
        frozen: :meth:`reset` and :meth:`init_from` do nothing.
    _ite : int
        Current iteration of the time loop.
    _step : float
        Model time step, in seconds (namelist ``rn_Dt``).
    _time : float
        Simulated time computed since the beginning of the segment, in
        seconds.
    _date : int or None
        Current calendar date of the simulation (set by the model once
        running, None otherwise).
    _date0 : int
        Starting calendar date (namelist ``nn_date0``).
    
    """
    def __init__(self, label):
        """
        Create an empty run segment with the given label.

        Namelists are read from the current working directory, the run is
        configured to start cold at ``nn_it000 = 1``, and its dumping
        directory is created (renamed as a ``_namesake`` if it already
        exists with results).

        Parameters
        ----------
        label : str
            Name of the run segment, e.g. ``"MY_NEMO_CFG.seg00"``.
        
        """

        self._label = label
        self._first_label = label
        self._lock = False
        self.init_from(None)


    def _init_dump_dir(self):
        """ 
        Create the run dumping directory, avoiding overwrites.

        If the directory ``<label>`` already exists and holds files, or if
        a ``<label>.FAILED`` twin exists, the run is renamed on the fly as
        ``<first_label>_namesake<NN>`` (NN = first free number) so previous
        results are preserved. The final directory is created at the end.
        
        """

        # dumping directory - rename Run if dir exists and contains results
        self._dump_dir = os.path.join(os.getcwd(), self._label)

        for nb in range(50):

            if os.path.isdir(self._dump_dir):
                files = [f for f in os.listdir(self._dump_dir) if f.startswith(self._label[:11])]
                if files:    
                    print(f"Warning: Run directory {self._dump_dir} exists")
                    self._label = self._first_label + f"_namesake{nb:02d}" 
                    self._dump_dir = os.path.join(os.getcwd(),self._label)
                else:
                    break
            
            elif os.path.isdir(self._dump_dir + ".FAILED"):
                print(f"Warning: Run directory {self._dump_dir} exists")
                self._label = self._first_label + f"_namesake{nb:02d}" 
                self._dump_dir = os.path.join(os.getcwd(),self._label)
            
            else:
                break

        print(f"RUN directory is {self._label}")
        os.makedirs( self._dump_dir , exist_ok=True)


    def format_date(self):
        """ 
        Format the simulated time of the segment as a calendar duration.

        Uses the same convention as :meth:`~Aronnax.driver.NEMO.advance`:
        years count for 365 days, months for 31 days.

        Returns
        -------
        str
            Elapsed simulated time since the segment start, formatted as
            ``"AAyMMmJJd"`` (e.g. ``"00y09m09d"`` for 9 years, 9 months
            and 9 days).
        
        """

        yy = int( self._time // 31536000.0 )
        mm = int( (self._time - yy*31536000.0) // 2678400.0 )
        dd = int( (self._time - yy*31536000.0 - mm*2678400.0 ) // 86400.0 )
        return f"{yy:02d}y" + f"{mm:02d}m" + f"{dd:02d}d"


    def next_restart_ite(self, end_ite):
        """ 
        Return the first iteration, at or after ``end_ite``, at which NEMO
        writes its restart files.

        The result is aligned on the coupling frequency ``nn_fsbc`` when
        sea ice is activated (``nn_ice = 2``), so that both ocean and ice
        restart files are produced in a consistent state. Otherwise it is
        simply ``end_ite``.

        Parameters
        ----------
        end_ite : int
            Target end iteration of the segment.

        Returns
        -------
        int
            Iteration at which the time loop can stop while still writing
            a complete restart.
        
        """

        # OCE
        rst_oce = max(self._ite + 1, end_ite)
        
        # ICE
        if self._nml_itm("nn_ice") == 2 :
            it0 = self._nml_itm("nn_it000")
            fsbc = self._nml_itm("nn_fsbc")

            if (self._ite - it0) % fsbc == 0:
                min_ice = self._ite + (self._ite - it0) % fsbc + 2*fsbc - 1
            else:
                min_ice = self._ite + fsbc - (self._ite - it0) % fsbc + 2*fsbc - 1
            
            if ( end_ite - fsbc - (end_ite - it0) % fsbc ) >= self._ite:
                max_ice = end_ite - (end_ite - it0) % fsbc + fsbc - 1
            else:
                max_ice = end_ite + fsbc - (end_ite - it0) % fsbc + fsbc - 1
            
            rst_ice = max( min_ice, max_ice )
        
        else:
            rst_ice = -1

        return max( rst_oce, rst_ice )


    def init_from(self, previous_run):
        """ 
        (Re)configure the run from an optional previous segment.

        Without argument, the run starts cold: namelists are read from the
        current working directory and the time loop starts at
        ``nn_it000 = 1``. With ``previous_run``, namelists are read from
        the corresponding directory and the run is set to resume from its
        restart files: ``ln_rstart`` is activated, restart prefixes and
        directories are set, and the loop continues from the previous
        ``nn_itend``. In both cases the run is then fully reset.

        Parameters
        ----------
        previous_run : str or None
            Label of the run directory to resume from (e.g.
            ``"MY_NEMO_CFG.seg00"``), or None for a cold start.

        Notes
        -----
        Does nothing if the run is locked. If ``previous_run`` does not
        exist or holds no restart files, a warning is printed and the
        restart is skipped (the run then keeps its cold-start
        configuration).
        
        """

        # do nothing if locked
        if self._lock:
            return
        
        # update namelists from starting point
        if previous_run is not None:
            restart_dir = os.path.join( os.getcwd(), previous_run )
            
            # check existence of restart directory
            if not os.path.isdir( restart_dir ):
                print(f"Warning: Restart directory {restart_dir} does not exist - skipped")
                return

            else:
                self._read_all_nml( restart_dir , "." + previous_run )
                
                # check restart files
                rst_prefix = f"{self._nml_itm('cn_exp')}_{self._nml_itm('nn_itend'):08d}_restart"
                rst_files = glob.glob(f"{restart_dir}/{rst_prefix}*")
                if len(rst_files) == 0:
                    print(f"Warning: No restart files in directory {restart_dir} - skipped")
                    return

                # configure restart
                self._cfg["namrun"]["ln_rstart"] = True
                self._cfg["namrun"]["cn_ocerst_in"] = rst_prefix
                self._cfg["namrun"]["cn_ocerst_indir"] = restart_dir
                self._cfg["namrun"]["nn_it000"] = self._nml_itm("nn_itend") + 1
                self._ice_cfg["nampar"]["cn_icerst_in"] = f"{rst_prefix}_ice"
                self._ice_cfg["nampar"]["cn_icerst_indir"] = restart_dir

        else:
            self._read_all_nml()
            self._cfg["namrun"]["nn_it000"] = 1
            self._cfg["namrun"]["ln_rstart"] = False

        # (re)init
        self.reset()


    def reset(self):
        """ 
        Reset the run segment to a pristine, ready-to-start state.

        Creates the dumping directory (handling namesakes), points ocean
        and ice restart outputs towards it, sets ``nn_itend`` to the
        highest iteration compatible with the time step and coupling
        frequency, and (re)initializes the segment time counter: current
        iteration from ``nn_it000``, simulated time to zero, dates from
        ``nn_date0``.

        Notes
        -----
        Does nothing if the run is locked.
        
        """

        if not self._lock:
            # dumping directory
            self._init_dump_dir()
            
            self._cfg["namrun"]["cn_exp"] = self._label
            self._cfg["namrun"]["cn_ocerst_out"] = "restart"
            self._cfg["namrun"]["cn_ocerst_outdir"] = self._dump_dir
            self._ice_cfg["nampar"]["cn_icerst_out"] = "restart_ice"
            self._ice_cfg["nampar"]["cn_icerst_outdir"] = self._dump_dir
            # end iteration is highest possible value, modulo fsbc
            self._cfg["namrun"]["nn_itend"] = int( (2**31-1) / self._nml_itm("rn_Dt") ) + self._nml_itm("nn_it000") - 1
            self._cfg["namrun"]["nn_itend"] -= self._cfg["namrun"]["nn_itend"] % self._nml_itm("nn_fsbc")  

            # Run status
            self._ite = self._nml_itm("nn_it000")
            self._step = self._nml_itm("rn_Dt")
            self._time = 0.0
            self._date = None
            self._date0 = self._nml_itm("nn_date0")


    def dump(self,error_dump):
        """ 
        Dump the finished run segment into its directory.

        Writes the segment namelists (with ``nn_itend`` set to the last
        computed iteration), copies the ``ocean.output`` log and moves all
        output NetCDF files into the dumping directory. On error the
        directory is renamed with a ``.FAILED`` suffix, marking the
        segment as crashed and freeing its label for a future namesake.

        Parameters
        ----------
        error_dump : bool
            Whether the run ended in error; True triggers the
            ``.FAILED`` renaming.
        
        """

        # namelists
        self._cfg["namrun"]["nn_itend"] = self._ite - 1
        self._write_all_nml( self._dump_dir, "." + self._label )

        # run files
        try:
            shutil.copy( "ocean.output", self._dump_dir + "/ocean.output." + self._label )
        except:
            None

        # results
        for file in glob.glob( self._nml_itm("cn_exp") + "*.nc"):
            shutil.move( file, self._dump_dir )

        # change directory name if error
        if error_dump:
            try:
                os.rename( self._dump_dir, self._dump_dir + ".FAILED" )
            except:
                None


    def _read_all_nml(self, nml_dir=os.getcwd(), suffix=""):
        """ Read the four segment namelists (OCE and ICE, cfg and ref). """
        # OCE and ICE only for now
        self._cfg = self._read_nml( os.path.join(nml_dir , "namelist_cfg" + suffix) )
        self._ref = self._read_nml( os.path.join(nml_dir , "namelist_ref" + suffix) )
        self._ice_cfg = self._read_nml( os.path.join(nml_dir , "namelist_ice_cfg" + suffix) )
        self._ice_ref = self._read_nml( os.path.join(nml_dir , "namelist_ice_ref" + suffix) )


    def _write_all_nml(self, output_dir=os.getcwd(), suffix=""):
        """ Write the four segment namelists (OCE and ICE, cfg and ref). """
        # OCE and ICE only for now
        self._write_nml( self._cfg, os.path.join(output_dir, "namelist_cfg" + suffix) )
        self._write_nml( self._ref, os.path.join(output_dir, "namelist_ref" + suffix) )
        self._write_nml( self._ice_cfg, os.path.join(output_dir, "namelist_ice_cfg" + suffix) )
        self._write_nml( self._ice_ref, os.path.join(output_dir, "namelist_ice_ref" + suffix) )


    def _read_nml(self, nml_name):
        """ 
        Read a namelist file under Fortran format.

        Parameters
        ----------
        nml_name : str
            Path of the namelist file to read.

        Returns
        -------
        f90nml.Namelist
            Parsed namelist, with grouped access to its items.
        
        """
        return f90nml.read(nml_name)


    def _write_nml(self, nml, output_file):
        """ 
        Write a namelist under Fortran format.

        Parameters
        ----------
        nml : f90nml.Namelist
            Namelist content to write.
        output_file : str
            Path of the destination file.
        
        """

        try:
            f90nml.write(nml,output_file,force=True)
        except:
            print(f"Writing namelists in Run directory failed -- skipped")


    def _nml_itm(self, item_label):
        """
        Retrieve a parameter value from the segment namelists.

        Parameters
        ----------
        item_label : str
            Name of the namelist parameter (case-insensitive), e.g.
            ``"rn_Dt"`` or ``"nn_it000"``.

        Returns
        -------
        object
            First matching value, searching through OCE and ICE cfg
            namelists first, then OCE and ICE ref namelists. None if the
            parameter appears in none of them (with a warning printed).
        
        """

        # Search first in OCE and ICE cfg, then ref with same order
        for nml in [ self._cfg, self._ref, self._ice_cfg, self._ice_ref ]:
            item_val = [ gr2 for gr1,gr2 in nml.groups() if item_label.lower() in gr1 ]
            if len(item_val) != 0:
                return item_val[0]

        print(f"Item {item_label} not found in {self._label} namelists")
        return None
