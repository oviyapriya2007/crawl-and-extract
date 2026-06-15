#pools.py
import multiprocessing as mp
from concurrent.futures import ProcessPoolExecutor,ThreadPoolExecutor

#creating processes and thread pools for CPU and I/O tasks respectively
_CPU_COUNT = max(2, mp.cpu_count() - 1)   #leave 1 core for the event loop and other tasks
_PROC_POOL = ProcessPoolExecutor(max_workers=_CPU_COUNT)
_IO_POOL   = ThreadPoolExecutor(max_workers=8)