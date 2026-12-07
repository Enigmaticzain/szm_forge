#include "IGESLoader.hpp"

#include <fstream>
#include <sstream>
#include <string>
#include <vector>

namespace SZM::CAD {

namespace {

std::vector<std::string> SplitGlobal(const std::string& global) {
    // IGES global section: comma-separated, 'H' strings, terminated by ';'
    std::vector<std::string> fields;
    std::string current;
    bool inString = false;
    for (size_t index = 0; index < global.size(); ++index) {
        const char c = global[index];
        if (c == '\'') {
            inString = !inString;
            continue;
        }
        if (c == ',' && !inString) {
            fields.push_back(current);
            current.clear();
            continue;
        }
        if (c == ';' && !inString) {
            fields.push_back(current);
            break;
        }
        current.push_back(c);
    }
    return fields;
}

std::string Trim(const std::string& value) {
    const size_t first = value.find_first_not_of(" \t\r\n");
    const size_t last = value.find_last_not_of(" \t\r\n");
    return first == std::string::npos ? "" : value.substr(first, last - first + 1);
}

} // namespace

IGESLoader::IgesMetadata IGESLoader::ParseHeader(const std::string& filePath) {
    IgesMetadata metadata;
    std::ifstream file(filePath, std::ios::binary);
    if (!file) {
        metadata.error = "cannot open IGES file";
        return metadata;
    }

    std::string line;
    std::string global;
    std::string start;
    bool sawTerminator = false;
    while (std::getline(file, line)) {
        if (line.empty()) continue;
        const char section = line.back();
        const std::string payload = line.substr(0, line.size() > 1 ? line.size() - 1 : 0);
        if (section == 'S') {
            if (start.size() < 4000) start += Trim(payload);
        } else if (section == 'G') {
            global += payload;
            if (payload.find(';') != std::string::npos) {
                sawTerminator = true;
                break;
            }
        } else if (section == 'D') {
            ++metadata.directoryEntryCount;
        }
    }

    if (global.empty() && !sawTerminator) {
        metadata.error = "no IGES global section found";
        return metadata;
    }

    const auto fields = SplitGlobal(global);
    if (fields.size() > 1) metadata.systemID = Trim(fields[1]);
    if (fields.size() > 18) metadata.date = Trim(fields[18]);
    if (fields.size() > 21) metadata.author = Trim(fields[21]);
    if (fields.size() > 22) metadata.organization = Trim(fields[22]);
    if (fields.size() > 14) {
        const std::string units = Trim(fields[14]);
        metadata.units = units == "2" ? "mm" : (units == "1" ? "inches" : units);
    }
    if (metadata.directoryEntryCount > 0) {
        // each directory entry occupies two 'D' lines
        metadata.directoryEntryCount /= 2;
    }
    return metadata;
}

} // namespace SZM::CAD
