#include <iostream>
#include <vector>
#include <string>
#include <filesystem>
#include <thread>
#include <mutex>
#include <fstream>
#include <chrono>

// Namespace alias to save typing
namespace fs = std::filesystem;

// The structure to hold our file data
struct FileRecord {
    std::string path;
    uintmax_t size;
    std::string hash;
};

// Global list to store results and a 'mutex' to protect it
std::vector<FileRecord> database;
std::mutex db_mutex;

// A "Dummy" Hash function to simulate high CPU work (SHA-256 simulation)
std::string calculate_hash(std::string filepath) {
    std::ifstream file(filepath, std::ios::binary);
    if (!file) return "ERROR";

    // We do some heavy math here to stress the CPU
    unsigned long long magic_number = 123456789;
    char buffer[4096];
    
    while (file.read(buffer, sizeof(buffer))) {
        for (int i = 0; i < file.gcount(); ++i) {
            magic_number = magic_number + (buffer[i] * 33) ^ 0xFF;
        }
    }
    return std::to_string(magic_number);
}

// The Worker Thread Function
void worker(std::vector<std::string> files_to_process) {
    for (const auto& path : files_to_process) {
        
        // 1. Get Size
        uintmax_t size = 0;
        try { size = fs::file_size(path); } catch(...) {}
        
        // 2. Get Hash (Heavy CPU task)
        std::string hash = calculate_hash(path);

        // 3. Save result safely (Locking)
        std::lock_guard<std::mutex> lock(db_mutex);
        database.push_back({path, size, hash});
    }
}

int main(int argc, char* argv[]) {
    if (argc < 2) {
        std::cout << "Usage: ./indexer <folder_path>" << std::endl;
        return 1;
    }

    std::string folder = argv[1];
    std::vector<std::string> all_files;

    std::cout << "--- Scanning C++ Indexer: " << folder << " ---" << std::endl;

    // Step 1: Scan Directory
    for (const auto& entry : fs::recursive_directory_iterator(folder)) {
        if (entry.is_regular_file()) {
            all_files.push_back(entry.path().string());
        }
    }
    std::cout << "Found " << all_files.size() << " files." << std::endl;

    auto start_time = std::chrono::high_resolution_clock::now();

    // Step 2: Threading Logic (Variant A)
    int thread_count = std::thread::hardware_concurrency(); // Use all cores
    std::vector<std::thread> threads;
    
    // Split files into chunks for each thread
    std::vector<std::vector<std::string>> chunks(thread_count);
    for (size_t i = 0; i < all_files.size(); ++i) {
        chunks[i % thread_count].push_back(all_files[i]);
    }

    // Launch threads
    for (int i = 0; i < thread_count; ++i) {
        threads.emplace_back(worker, chunks[i]);
    }

    // Wait for threads to finish
    for (auto& t : threads) {
        t.join();
    }

    auto end_time = std::chrono::high_resolution_clock::now();
    std::chrono::duration<double> elapsed = end_time - start_time;

    std::cout << "--- Finished in " << elapsed.count() << " seconds ---" << std::endl;

    // Step 3: Simple Query Output (Proof of concept)
    std::cout << "\n[Query Demo] First 3 Files hashed:" << std::endl;
    for (int i = 0; i < 3 && i < database.size(); ++i) {
        std::cout << database[i].path << " [" << database[i].hash << "]" << std::endl;
    }

    return 0;
}