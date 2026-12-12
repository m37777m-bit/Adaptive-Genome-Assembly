// Strict, uncompressed, four-line FASTQ filtering by exact first-token read ID.
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <stdexcept>
#include <string>
#include <unordered_set>
namespace fs = std::filesystem;
std::string token(std::string line) {
    std::istringstream in(line);
    in >> line;
    if (!line.empty() && line[0] == '@') line.erase(0, 1);
    return line;
}
void strip_cr(std::string& line) {
    if (!line.empty() && line.back() == '\r') line.pop_back();
}
int main(int argc, char** argv) {
    if (argc != 4) {
        std::cerr << "Usage: Filtered INPUT.fastq IDS.txt NEW_OUTPUT_DIRECTORY\n"
                  << "IDs must be one per line, not an FCS result table. Gzip input is unsupported.\n";
        return 2;
    }
    fs::path output;
    bool reserved = false;
    try {
        std::ifstream reads(argv[1]), ids(argv[2]);
        if (!reads || !ids) throw std::runtime_error("Cannot open input FASTQ or ID list");
        output = fs::absolute(argv[3]);
        if (!output.parent_path().empty()) fs::create_directories(output.parent_path());
        if (!fs::create_directory(output)) throw std::runtime_error("Output directory already exists");
        reserved = true;
        std::unordered_set<std::string> contaminants;
        std::string line;
        while (std::getline(ids, line)) {
            if (line.find_first_not_of(" \t\r") == std::string::npos) continue;
            contaminants.insert(token(line));
        }
        if (ids.bad()) throw std::runtime_error("ID list read error");
        std::ofstream out(output / "hifi.fastq.partial");
        if (!out) throw std::runtime_error("Cannot create FASTQ output");
        std::size_t total = 0, kept = 0;
        std::string header, sequence, plus, quality;
        while (std::getline(reads, header)) {
            if (!std::getline(reads, sequence) || !std::getline(reads, plus) || !std::getline(reads, quality))
                throw std::runtime_error("Truncated FASTQ record " + std::to_string(total + 1));
            strip_cr(header); strip_cr(sequence); strip_cr(plus); strip_cr(quality);
            if (header.empty() || header[0] != '@' || token(header).empty() ||
                plus.empty() || plus[0] != '+' || sequence.empty() || sequence.size() != quality.size() ||
                sequence.find_first_of(" \t") != std::string::npos)
                throw std::runtime_error("Malformed FASTQ record " + std::to_string(total + 1));
            for (unsigned char c : quality)
                if (c < 33 || c > 126) throw std::runtime_error("Invalid quality character");
            if (plus.size() > 1 && token(plus.substr(1)) != token(header))
                throw std::runtime_error("Mismatched FASTQ '+' identifier");
            ++total;
            if (!contaminants.count(token(header))) {
                out << header << '\n' << sequence << '\n' << plus << '\n' << quality << '\n';
                ++kept;
            }
        }
        if (reads.bad()) throw std::runtime_error("FASTQ read error");
        if (!total) throw std::runtime_error("Empty FASTQ");
        out.close();
        if (!out) throw std::runtime_error("FASTQ write failed (disk full?)");
        if (!kept) throw std::runtime_error("All reads removed; refusing an empty assembly input");
        std::ofstream summary(output / "run_summary.txt");
        summary << "Total reads: " << total << "\nKept: " << kept << "\nFiltered: " << total-kept
                << "\nUnique contaminant IDs: " << contaminants.size() << '\n';
        summary.close();
        if (!summary) throw std::runtime_error("Summary write failed");
        fs::rename(output / "hifi.fastq.partial", output / "hifi.fastq");
        std::cout << "Filtering complete: " << (output / "hifi.fastq") << '\n';
    } catch (const std::exception& e) {
        if (reserved) {
            std::error_code ec;
            fs::remove(output / "hifi.fastq.partial", ec);
        }
        std::cerr << "ERROR: " << e.what() << '\n';
        return 1;
    }
}
