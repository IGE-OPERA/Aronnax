"""
field.py - This module contains the DistributedField object to observe and modify NEMO variables from Python.

* Copyright (c) 2025 IGE-OPERA-OCEAN
    Aronnax is released under CecILL License
    See the `LICENSE <https://github.com/IGE-OPERA/Aronnax/blob/main/LICENSE>`_ file for details.

"""

class DistributedField:
    """
    A model variable, observed from Python and split across NEMO workers.

    A ``DistributedField`` is a live view on a NEMO variable: it gives
    read and write access to the variable chunks held by each worker.
    Chunks are accessed by rank through the ``field[rank]`` syntax, one
    chunk per worker (``rank = 0 .. nchunk-1``). Fields are created
    through :meth:`Aronnax.driver.NEMO.field`, never directly.

    Two flavors coexist, depending on the ``save`` flag chosen at
    creation:

    - monitoring fields (default) are automatically refreshed after each
      :meth:`Aronnax.driver.NEMO.advance`: they follow the model state;
    - frozen fields (``save=True``) keep their content in worker memory
      across advances, until explicitly refreshed with :meth:`reload`.

    Frozen fields and :meth:`apply` are the building blocks of online
    interventions: modify the model state at run time, compute compound
    diagnostics without altering the model, etc.

    Attributes
    ----------
    name : str
        Name of the underlying NEMO variable.
    nchunk : int
        Number of chunks the field is split into; one per worker.
    save : bool
        Whether the field is frozen (True) or monitoring (False).
    
    """
    _hash = 0

    def __init__(self, backend, name, save=False):
        """
        Create a field bound to a NEMO variable.

        The field content is immediately pulled from the model into
        worker memory (see :meth:`reload`).

        Parameters
        ----------
        backend : MPIBackend
            Backend through which commands are sent to the workers.
        name : str
            Name of the NEMO variable to observe.
        save : bool, optional
            If True, freeze the field content between advances of the
            time loop. Default is False (monitoring).
        
        """

        self._backend = backend
        self.name = name
        self.nchunk = backend.nproc
        self.save = save
        self.id = str( DistributedField._hash )
        DistributedField._hash += 1
        self.reload()

    def __del__(self):
        """ 
        Free the field worker memory before garbage collection, if the
        workers are still running.
        
        """
        if self._backend.process is not None:
            self.free()

    def __getitem__(self, rank):
        """
        Get one chunk of the field from a worker.

        For monitoring fields, the whole field is refreshed first, so
        the returned chunk reflects the current model state. For frozen
        fields, the chunk is returned as stored at the last
        :meth:`reload`.

        Parameters
        ----------
        rank : int
            Rank of the worker holding the requested chunk
            (``0 .. nchunk-1``).

        Returns
        -------
        numpy.ndarray or None
            The chunk array, or None if the workers failed to answer.
        
        """

        # Update array content
        if not self.save:
            self.reload()

        # Check chunk value
        if rank < 0 or rank >= self.nchunk:
            raise ValueError(f"Invalid chunk value: must be between 0 and {self.nchunk-1}")

        # Get array chunk
        try:
            fld = self._backend.get_local(self.name, rank, self.id)
        except Exception as e:
            print(e)
            fld = None
    
        return fld


    def __setitem__(self, rank, val):
        """
        Set one chunk of the field on a worker.

        The new value is written directly into the model variable held
        by the target worker: it is used by the next iterations of the
        time loop.

        Parameters
        ----------
        rank : int
            Rank of the worker holding the chunk (``0 .. nchunk-1``).
        val : numpy.ndarray
            New value of the chunk.
        
        """
        # Check chunk value
        if rank < 0 or rank >= self.nchunk:
            raise ValueError(f"Invalid chunk value: must be between 0 and {self.nchunk-1}") 
        
        # Send array
        try:
            self._backend.set_local(self.name, rank, val)
        except Exception as e:
            print(e)


    def reload(self):
        """ 
        Refresh the field content from the current model state.

        Any copy previously held in worker memory is freed, and a fresh
        copy of the model variable is pulled into each worker. This is
        the way to unfreeze a frozen field, or to re-synchronize a
        monitoring field outside of :meth:`Aronnax.driver.NEMO.advance`.
        
        """

        self.free()
        try:
            self._backend.pull(self.name, self.id)
        except Exception as e:
            print(e)


    def impose(self):
        """ 
        Push the stored field content back into the model.

        The copy held in worker memory overwrites the model variable,
        on every worker. Typically used after :meth:`apply` with
        ``impose=False``, or to reset a frozen field onto the model.
        
        """

        try:
            self._backend.push(self.name, self.id)
        except Exception as e:
            print(e)


    def apply(self, func, arg_fields, impose=True):
        """
        Apply a function on the field, worker by worker.

        ``func`` is executed by each worker on the local chunks of the
        argument fields, and the result becomes the new content of this
        field. All fields involved must be split the same way (same
        workers, hence same chunking). Argument fields are reloaded
        first unless they are frozen.

        Parameters
        ----------
        func : callable
            Function taking as many arrays as ``arg_fields`` and
            returning one array (e.g. ``lambda x: x * 2``).
        arg_fields : list of DistributedField
            Fields to pass as arguments to ``func``.
        impose : bool, optional
            If True (default), the result is immediately imposed onto
            the model. If False, the result stays in worker memory and
            the field turns frozen: inspect it with :meth:`__getitem__`
            and impose it later with :meth:`impose`.
        
        """
        self.reload() if not self.save else None
        
        for f in arg_fields:
            f.reload() if not f.save else None
        
        try:
            self._backend.apply(func, self.id, arg_fields)
        except Exception as e:
            print(e)
       
        if impose:
            self.impose()
        else:
            self.save = True


    def free(self):
        """ 
        Free the field copy held in worker memory.

        After this call, chunk access triggers a fresh communication
        with the model. Monitoring fields are freed automatically after
        each :meth:`Aronnax.driver.NEMO.advance`; frozen ones only on
        deletion.
        
        """

        try:
            self._backend.purge(self.id)
        except Exception as e:
            print(e)
