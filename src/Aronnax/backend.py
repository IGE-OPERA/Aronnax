"""
backend.py - This module contains the interface that sends commands to the NEMO workers and collects their feedback.

* Copyright (c) 2025 IGE-OPERA-OCEAN
    Aronnax is released under CecILL License
    See the `LICENSE <https://github.com/IGE-OPERA/Aronnax/blob/main/LICENSE>`_ file for details.

"""
# external modules
import subprocess
import json
import cloudpickle
import pickle
import base64
import sys
import os

class MPIBackend:
    """
    Interface between the driver and the NEMO workers.

    An ``MPIBackend`` launches the worker processes (one sequential
    process, or ``mpirun`` / ``srun`` in parallel), exchanges JSON
    commands with them over their standard input and output, and reports
    their feedback to the driver. It is created internally by the
    :class:`~Aronnax.driver.NEMO` driver; end users never manipulate it
    directly.

    Attributes
    ----------
    nproc : int
        Number of workers the backend launches.
    process : subprocess.Popen or None
        The workers, once started; None while offline.
    
    """
    def __init__(self, nproc=1, verbose=True):
        """
        Create the backend, without starting the workers.

        Parameters
        ----------
        nproc : int, optional
            Number of workers to launch. One sequential worker if 1,
            otherwise ``mpirun`` (or ``srun`` under SLURM). Default
            is 1.
        verbose : bool, optional
            If True, worker logs are redirected to the standard output,
            otherwise to a sink file. Default is True.
        
        """

        self.nproc = nproc
        self.process = None
        if verbose:
            self.log_stream = sys.stdout 
        else: 
            self.log_stream = open(os.devnull, 'w')

    def start_workers(self):
        """ Launch the worker processes (sequential or MPI). """
        if self.process is not None:
            return
       
        # sequential, srun or mpirun
        if self.nproc == 1:
            start_cmd = [ "python3", "-m", "Aronnax.worker" ]
        else:
            mpi_cmd = "srun" if "SLURM_JOB_ID" in os.environ else "mpirun"
            start_cmd = [ mpi_cmd, "-n", str(self.nproc), "python3", "-m", "Aronnax.worker" ]

        self.process = subprocess.Popen(
            start_cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self.log_stream,
            text=True
        )

    def stop_workers(self):
        """ Send the STOP command and wait for the workers to exit. """
        if self.process is not None:
            if self.process.poll() is None:
                self._send({"cmd": "STOP"})
            self.process.wait()
            self.process = None

    def _send(self, cmd):
        """ Send a JSON command and wait for the worker feedback. """
        if self.process is None:
            raise RuntimeError("Worker is not running")

        self.process.stdin.write(json.dumps(cmd) + "\n")
        self.process.stdin.flush()

        # Messages from workers
        while True:
            line = self.process.stdout.readline()
            if not line:
                self.stop_workers()
                raise RuntimeError("Worker died unexpectedly.")

            line = line.strip()

            # Redirect other logs
            if not line.startswith("{"):
                print(line, file=self.log_stream)
                continue

            # Worker feedbacks (JSON)
            try:
                return json.loads(line)
            except json.JSONDecodeError:
                print(f"Invalid JSON from worker: {line}", file=self.log_stream)
                continue


    def init(self):
        """ Initialize NEMO; return first iteration and date. """
        result = self._send({"cmd": "init"})

        if result["status"] == "error":
            raise RuntimeError(result.get("traceback", "Worker could not run 'init'"))
        return result["first_ite"], result["date"]


    def advance(self, ite_start, ite_end, rst):
        """ Run the time loop between two iterations; return status and date. """
        result = self._send({"cmd": "advance", "ite_start": ite_start, "ite_end": ite_end, "rst": rst})
        
        if result["status"] == "error":
            raise RuntimeError(result.get("traceback", "Worker could not run 'advance'"))
        return result["info"], result["date"]


    def finalize(self):
        """ Finalize NEMO on every worker. """
        result = self._send({"cmd": "finalize"})
        
        if result["status"] == "error":
            raise RuntimeError(result.get("traceback", "Worker could not run 'finalize'"))


    def pull(self, varname, varid):
        """ Pull a model variable copy into every worker memory. """
        result = self._send({"cmd": "pull", "varname": varname, "key": varid})

        if result["status"] == "error":
            raise RuntimeError(result.get("traceback", "Worker could not run 'pull'"))


    def get_local(self, varname, rank, varid):
        """ Return one chunk of a model variable from a worker. """
        result = self._send({"cmd": "get_local", "varname": varname, "rank": rank, "key": varid})

        if result["status"] == "error":
            raise RuntimeError(result.get("traceback", "Worker could not run 'get_local'"))

        data = base64.b64decode(result["result"])
        return pickle.loads(data)


    def push(self, varname, varid):
        """ Push the stored field copy back into the model. """
        result = self._send({"cmd": "push", "varname": varname, "key": varid})

        if result["status"] == "error":
            raise RuntimeError(result.get("traceback", "Worker could not run 'push'"))


    def set_local(self, varname, rank, val):
        """ Write one chunk of a model variable on a worker. """
        payload = base64.b64encode( pickle.dumps(val, protocol=pickle.HIGHEST_PROTOCOL) ).decode()
        result = self._send({"cmd": "set_local", "varname": varname, "rank": rank, "val": payload})

        if result["status"] == "error":
            raise RuntimeError(result.get("traceback", "Worker could not run 'set_local'"))


    def apply(self, func, varid, arg_fields):
        """ Execute a Python function on the workers. """
        payload = base64.b64encode(cloudpickle.dumps(func)).decode()
        result = self._send({"cmd": "apply", "key": varid, "func": payload, "args": [f.id for f in arg_fields] })

        if result["status"] == "error":
            raise RuntimeError(result.get("traceback", "Worker could not run 'apply'"))


    def purge(self, varid):
        """ Free the stored copy of a field in worker memory. """
        result = self._send({"cmd" : "purge", "key" : varid})

        if result["status"] == "error":
            raise RuntimeError(result.get("traceback", "Worker could not run 'purge'"))


