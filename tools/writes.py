"""The build's write log: every write into the executable or a resource goes through Log.put, with the bytes of the
clean original it replaces. tools/audit.py checks the log against the built bytes (no missing, stray or overlapping
write) and, separately, against ranges it declares from the original alone."""


class Log(list):
    """[(offset, original bytes, new bytes, writer)], the form tools/romdiff.py checks. Bytes past the end of the
    original count as 0xFF."""

    def __init__(self, original):
        super().__init__()
        self.original = original

    def put(self, buffer, offset, data, by):
        data = bytes(data)
        if offset > len(buffer):
            raise ValueError(f"{by}: write at {offset:#x} leaves a gap")
        buffer[offset:offset + len(data)] = data
        self.append((offset, bytes(self.original[offset:offset + len(data)]).ljust(len(data), b"\xff"), data, by))

    def splice(self, buffer, offset, length, data, by):
        """Replace `length` original bytes with `data` of any length; what follows moves. The entry's old and new
        bytes then differ in length, and offsets stay those of the original."""
        data = bytes(data)
        buffer[offset:offset + length] = data
        self.append((offset, bytes(self.original[offset:offset + length]), data, by))
