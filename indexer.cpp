#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

namespace fs = std::filesystem;

// run command and capture first line
static std::string run_first_line(const std::string& cmd) {
    std::string result;
    FILE* pipe = popen(cmd.c_str(), "r");
    if (!pipe) return "";
    char buffer[512];
    if (fgets(buffer, sizeof(buffer), pipe)) result = buffer;
    pclose(pipe);
    return result;
}

// SHA-256 using macOS tool
static std::string sha256_mac(const fs::path& p) {
    std::string cmd = "shasum -a 256 \"" + p.string() + "\"";
    std::string out = run_first_line(cmd); // "<hash>  <filename>"
    auto pos = out.find(' ');
    if (pos != std::string::npos) return out.substr(0, pos);
    return out;
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "Usage: ./indexer <folder>\n";
        return 1;
    }

    fs::path root = argv[1];

    std::cout << "--- Scanning C++ Indexer: " << root.string() << " ---\n";

    // Build file list
    std::vector<fs::path> files;
    for (auto const& entry : fs::recursive_directory_iterator(root)) {
        if (entry.is_regular_file()) files.push_back(entry.path());
    }

    std::cout << "Found " << files.size() << " files.\n";

    auto start = std::chrono::steady_clock::now();

    // Output file 
    std::ofstream out("results/cpp_index.jsonl");
    fs::create_directories("results");

    // Index all files
    int shown = 0;
    std::cout << "\n[Query Demo] First 3 files hashed:\n";

    for (auto const& p : files) {
        unsigned long long size_bytes = 0;
        try { size_bytes = fs::file_size(p); } catch (...) { size_bytes = 0; }

        std::string hash = sha256_mac(p);

        // Write JSONL record 
        out << "{"
            << "\"filename\":\"" << p.string() << "\","
            << "\"size_bytes\":" << size_bytes << ","
            << "\"owner\":\"n/a\","
            << "\"hash_algo\":\"sha256\","
            << "\"hash\":\"" << hash << "\""
            << "}\n";

        if (shown < 3) {
            std::cout << " - " << p.string() << " [" << size_bytes << "]\n";
            shown++;
        }
    }

    auto end = std::chrono::steady_clock::now();
    std::chrono::duration<double> secs = end - start;

    std::cout << "\n--- Finished in " << secs.count() << " seconds ---\n";
    return 0;
}
