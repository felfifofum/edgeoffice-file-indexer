import argparse
import hashlib
import json
import os
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from multiprocessing import Pool

def get_owner_name(path: Path):
    try:
        import pwd
        st = path.stat()
        return pwd.getpwuid(st.st_uid).pw_name
    except Exception:
        return None


# Hashing
def compute_hash(path: Path, algo: str) -> str:
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        while True:
            chunk = f.read(1024 * 1024)  # 1MB blocks
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def index_one_file(path: Path, algo: str) -> dict:
    try:
        st = path.stat()
        return {
            "filename": str(path),
            "size_bytes": int(st.st_size),
            "mtime_epoch": int(st.st_mtime),
            "owner": get_owner_name(path),
            "hash_algo": algo,
            "hash": compute_hash(path, algo),
        }
    except Exception as e:
        return {"filename": str(path), "error": str(e)}


def list_all_files(root: Path) -> list[Path]:
    files: list[Path] = []
    for dirpath, _, filenames in os.walk(root):
        for name in filenames:
            files.append(Path(dirpath) / name)
    return files


# Scheduling
def schedule_files(files: list[Path], sched: str) -> list[Path]:
    # FCFS
    if sched == "fcfs":
        return files

    def safe_size(p: Path) -> int:
        try:
            return p.stat().st_size
        except Exception:
            return 0

    small, medium, large = [], [], []

    for p in files:
        sz = safe_size(p)
        if sz < 100_000:
            small.append(p)
        elif sz < 10_000_000:
            medium.append(p)
        else:
            large.append(p)

    # MLFQ
    if sched == "mlfq":
        return small + medium + large

    # RR
    if sched == "rr":
        out: list[Path] = []
        i = 0
        while small or medium or large:
            if i % 3 == 0 and small:
                out.append(small.pop(0))
            elif i % 3 == 1 and medium:
                out.append(medium.pop(0))
            elif i % 3 == 2 and large:
                out.append(large.pop(0))
            else:
                if small:
                    out.append(small.pop(0))
                elif medium:
                    out.append(medium.pop(0))
                elif large:
                    out.append(large.pop(0))
            i += 1
        return out

    raise ValueError("Unknown scheduler")


# Variants
def run_thread(files: list[Path], algo: str, workers: int) -> list[dict]:
    with ThreadPoolExecutor(max_workers=workers) as ex:
        return list(ex.map(lambda p: index_one_file(p, algo), files))


def _mp_worker(args):
    p_str, algo = args
    return index_one_file(Path(p_str), algo)


def run_process(files: list[Path], algo: str, workers: int) -> list[dict]:
    with Pool(processes=workers) as pool:
        # map keeps the scheduled order (easy to explain)
        return pool.map(_mp_worker, [(str(p), algo) for p in files])

def bytes_to_mb(n: int) -> float:
    return round(n / (1024 * 1024), 2)

def print_query_demo(records: list[dict], min_mb: float = 10.0, first_n_checksums: int = 3):
    print(f"\n[Query Demo] Listing files larger than {int(min_mb)}MB:")
    threshold = int(min_mb * 1024 * 1024)

    big = []
    for r in records:
        if r.get("error"):
            continue
        if int(r.get("size_bytes", 0)) > threshold:
            big.append(r)

    if not big:
        print(" - (none)")
    else:
        for r in big:
            mb = bytes_to_mb(int(r["size_bytes"]))
            print(f" - {r['filename']} ({mb} MB)")

    print(f"\n[Query Demo] Showing first {first_n_checksums} Checksums:")
    shown = 0
    for r in records:
        if r.get("error"):
            continue
        if r.get("hash"):
            print(f" - {r['filename']} : {r['hash']}")
            shown += 1
            if shown >= first_n_checksums:
                break
    if shown == 0:
        print(" - (none)")


# Main prog starts here

def main():
    ap = argparse.ArgumentParser(description="EdgeOffice File Indexer (Python) - beginner readable output")
    ap.add_argument("root", help="Folder to scan (e.g. ./test_data)")
    ap.add_argument("variant", choices=["thread", "process"], help="Variant A=thread, Variant B=process")
    ap.add_argument("--out", default="results/python_index.jsonl", help="Where to write JSONL output")
    ap.add_argument("--hash", default="sha256", choices=["sha256", "sha1", "md5", "blake2b"])
    ap.add_argument("--workers", type=int, default=os.cpu_count() or 4)
    ap.add_argument("--sched", default="fcfs", choices=["fcfs", "rr", "mlfq"])
    ap.add_argument("--demo-min-mb", type=float, default=10.0)

    args = ap.parse_args()

    root = Path(args.root)

    print(f"--- Scanning folder: {root} ---")
    files = list_all_files(root)
    files = schedule_files(files, args.sched)

    print(f"Found {len(files)} files. Starting Indexing ({args.variant})...")
    start = time.perf_counter()

    if args.variant == "thread":
        records = run_thread(files, args.hash, args.workers)
    else:
        records = run_process(files, args.hash, args.workers)

    end = time.perf_counter()
    print(f"--- Finished in {round(end - start, 4)} seconds ---")
    print(f"Scheduler used: {args.sched}, Hash: {args.hash}, Workers: {args.workers}")

    # Output folder
    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w", encoding="utf-8") as f:
        for r in records:
            f.write(json.dumps(r) + "\n")

    print_query_demo(records, min_mb=args.demo_min_mb, first_n_checksums=3)


if __name__ == "__main__":
    main()
