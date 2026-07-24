#include <iostream>
#include <fstream>
#include <sstream>
#include <string>
#include <unordered_set>
#include <algorithm>

using namespace std;

string trim(const string &str) {
    size_t first = str.find_first_not_of(" \t\r\n");
    if (first == string::npos) return "";
    size_t last = str.find_last_not_of(" \t\r\n");
    return str.substr(first, last - first + 1);
}

int main() {
    string csvPath = "/90daydata/pbarc/sheina.sim/More_test_data_for_Montse/RawHiFiData/hifi.fastq";
    string contaminantPath = "/90daydata/pbarc/sheina.sim/More_test_data_for_Montse/FCS_Adaptor_Output/contaminated_ids.txt";
    string fastqOutPath = "/90daydata/pbarc/sheina.sim/More_test_data_for_Montse/FCS_Adaptor_Output/cleaned_sequences/hifi.fastq";
    string summaryOutPath = "/90daydata/pbarc/sheina.sim/More_test_data_for_Montse/FCS_Adaptor_Output/cleaned_sequences/run_summary.txt";

    ifstream csvFile(csvPath);
    ifstream contaminantFile(contaminantPath);
    ofstream fastqOut(fastqOutPath);
    ofstream summaryOut(summaryOutPath);

    if (!csvFile.is_open()) { cerr << "ERROR: Could not open hifi.fastq\n"; return 1; }
    if (!contaminantFile.is_open()) { cerr << "ERROR: Could not open contaminant_ids.txt\n"; return 1; }
    if (!fastqOut.is_open()) { cerr << "ERROR: Could not create FASTQ output.\n"; return 1; }
    if (!summaryOut.is_open()) { cerr << "ERROR: Could not create summary text file.\n"; return 1; }

    unordered_set<string> contaminantIDs;
    string id;
    while (getline(contaminantFile, id)) {
        id = trim(id);
        if (!id.empty() && id[0] == '@') {
            id.erase(0, 1);
        }
        id = trim(id);
        if (!id.empty()) {
            contaminantIDs.insert(id);
        }
    }
    contaminantFile.close();

    cout << "Loaded " << contaminantIDs.size() << " unique contaminant IDs.\n\n";

    size_t totalExpectedReads = 0;
    size_t keptReads = 0;
    size_t filteredReads = 0;
    size_t malformedRecords = 0;

    string line1, line2, line3, line4;
    while (getline(csvFile, line1)) {
        // Check if the remaining 3 lines exist to ensure record integrity
        if (!getline(csvFile, line2) || !getline(csvFile, line3) || !getline(csvFile, line4)) {
            malformedRecords++;
            break;
        }
        
       
        totalExpectedReads++; 

        stringstream ss(line1);
        string seqName;
        ss >> seqName;
        seqName = trim(seqName);

        if (!seqName.empty() && seqName[0] == '@') {
            seqName.erase(0, 1);
        }

        if (contaminantIDs.find(seqName) != contaminantIDs.end()) {
            filteredReads++;
            continue;
        }

        fastqOut << line1 << "\n" << line2 << "\n" << line3 << "\n" << line4 << "\n";
        keptReads++;
    }

    csvFile.close();
    fastqOut.close();

    size_t totalProcessed = keptReads + filteredReads;

    summaryOut << "Total expected reads in file: " << totalExpectedReads << "\n";
    summaryOut << "Total successfully processed: " << totalProcessed << "\n";
    summaryOut << "Reads kept                : " << keptReads << "\n";
    summaryOut << "Reads filtered            : " << filteredReads << "\n";
    summaryOut << "Malformed                 : " << malformedRecords << "\n";

    if (malformedRecords > 0) {
        summaryOut << "didn't find all the reads (file truncated)\n";
    } else {
        summaryOut << "all reads found\n";
    }

    summaryOut.close();
    cout << "Filtering complete. Summary written to: " << summaryOutPath << "\n";
    return 0;
}
