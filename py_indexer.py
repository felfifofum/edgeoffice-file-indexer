import os
import sys
import time
import hashlib
import concurrent.futures

# Store results
database = []

def get_metadata_and_hash(filepath):
    """
    Worker function: Gets file info and calculates SHA-256.
    """
    try:
        # 1. Get simple metadata
        stats = os.stat(filepath)
        size_bytes = stats.st_size
        
        # 2. Calculate Hash (SHA-256)
        # We read the file in chunks so it doesn't crash on big files
        hasher = hashlib.sha256()
        with open(filepath, 'rb') as f:
            while chunk := f.read(8192):
                hasher.update(chunk)
        
        file_hash = hasher.hexdigest()
        
        # Return the record as a simple dictionary
        return {
            "name": filepath,
            "size": size_bytes,
            "hash": file_hash
        }
    except Exception as e:
        return None

def main():
    # Simple CLI check
    if len(sys.argv) < 3:
        print("Usage: python py_indexer.py <folder_path> <mode: thread/process>")
        return

    folder = sys.argv[1]
    mode = sys.argv[2] # 'thread' or 'process'

    print(f"--- Scanning folder: {folder} ---")
    
    # Step 1: Find all files
    all_files = []
    for root, dirs, files in os.walk(folder):
        for name in files:
            all_files.append(os.path.join(root, name))
    
    print(f"Found {len(all_files)} files. Starting Indexing ({mode})...")
    
    start_time = time.time()

    # Step 2: Run the Indexer (The Variant Logic)
    results = []
    
    if mode == "thread":
        # Variant A: Threading (Good for I/O, bad for CPU because of GIL)
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
            results = list(executor.map(get_metadata_and_hash, all_files))
            
    elif mode == "process":
        # Variant B: Multiprocessing (Bypasses GIL, uses all Cores)
        with concurrent.futures.ProcessPoolExecutor() as executor:
            results = list(executor.map(get_metadata_and_hash, all_files))

    end_time = time.time()
    total_time = end_time - start_time
    
    # Filter out any errors (None)
    clean_results = [r for r in results if r is not None]

    print(f"--- Finished in {total_time:.4f} seconds ---")

    # Step 3: The CLI Query Logic (Hardcoded for simplicity/PoC)
    # The brief asks to "find > X MB" and "checksum <filename>"
    
    print("\n[Query Demo] Listing files larger than 10MB:")
    for item in clean_results:
        if item['size'] > (10 * 1024 * 1024): # 10MB
            print(f"- {item['name']} ({item['size']/1024/1024:.2f} MB)")

    print("\n[Query Demo] Showing first 3 Checksums:")
    for item in clean_results[:3]:
        print(f"- {item['name']} : {item['hash']}")

if __name__ == "__main__":
    main()