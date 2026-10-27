"""Load time, memory and search times of the place index (natal phase 1).

    python tools/verify/places_index.py data

Windows only: the working set is read with GetProcessMemoryInfo.
"""
import ctypes
import ctypes.wintypes as w
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # the project root
from astrocal.core.datafiles import files_under, sha256_of  # noqa: E402
from astrocal.natal import places  # noqa: E402

QUERIES = ("Malmo", "Goteborg", "Tromso", "Koln", "Lund, Sweden", "Lund, Swe", "sa", "Stockholm")


class ProcessMemoryCounters(ctypes.Structure):
    _fields_ = [("cb", w.DWORD), ("PageFaultCount", w.DWORD),
                ("PeakWorkingSetSize", ctypes.c_size_t), ("WorkingSetSize", ctypes.c_size_t),
                ("QuotaPeakPagedPoolUsage", ctypes.c_size_t), ("QuotaPagedPoolUsage", ctypes.c_size_t),
                ("QuotaPeakNonPagedPoolUsage", ctypes.c_size_t), ("QuotaNonPagedPoolUsage", ctypes.c_size_t),
                ("PagefileUsage", ctypes.c_size_t), ("PeakPagefileUsage", ctypes.c_size_t)]


def working_set_mb():
    """(current, peak) working set of this process in MB."""
    kernel32, psapi = ctypes.windll.kernel32, ctypes.windll.psapi
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    psapi.GetProcessMemoryInfo.argtypes = [ctypes.c_void_p, ctypes.c_void_p, w.DWORD]
    c = ProcessMemoryCounters()
    c.cb = ctypes.sizeof(c)
    psapi.GetProcessMemoryInfo(kernel32.GetCurrentProcess(), ctypes.byref(c), c.cb)
    return c.WorkingSetSize / 2**20, c.PeakWorkingSetSize / 2**20


def main(argv):
    if len(argv) != 1:
        sys.exit(__doc__)
    data = argv[0]
    sums = {rel: sha256_of(f"{data}/{rel}") for rel in files_under(data, "geonames")}
    before = working_set_mb()[0]
    start = time.perf_counter()
    index = places.load(f"{data}/geonames", sums)
    seconds = time.perf_counter() - start
    now, peak = working_set_mb()
    print(f"places {len(index)}, index keys {len(index.keys)}, skipped without zone "
          f"{index.skipped_without_zone}")
    print(f"load {seconds:.2f} s; working set +{now - before:.0f} MB (peak {peak:.0f} MB)")
    for query in QUERIES:
        start = time.perf_counter()
        found = index.search(query)
        ms = (time.perf_counter() - start) * 1000
        print(f"  {query!r:16} {ms:6.1f} ms  {[s.label for s in found[:3]]}")


if __name__ == "__main__":
    main(sys.argv[1:])
