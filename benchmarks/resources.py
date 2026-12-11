"""Measure full-scan retrieval over growing namespaces on generated administrative notes."""
import json
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from smriti import MemoryStore

def main():
    reports=[]
    with TemporaryDirectory() as tmp:
        path=Path(tmp)/"bench.db"
        store=MemoryStore(path)
        prior=0
        for count in (100,500,1000):
            for i in range(prior,count):
                store.create("bench",f"Depot {i} electricity supply inspection scheduled for shift {i%7}.")
            timings=[]
            for _ in range(15):
                start=perf_counter()
                store.search("bench","power outage",method="hybrid")
                timings.append((perf_counter()-start)*1000)
            reports.append({"records":count,"db_bytes":path.stat().st_size,"median_ms":round(median(timings),3),
                            "bytes_per_record":round(path.stat().st_size/count,1)})
            prior=count
    return reports

if __name__=="__main__":
    print(json.dumps(main(),indent=2))
