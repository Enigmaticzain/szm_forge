#pragma once

#include "Data/UUIDGenerator.hpp"
#include <charconv>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <limits>
#include <sstream>
#include <string_view>
#include <vector>

namespace SZM::Workshop3D::Record {

inline std::string UUIDToString(const UUID& id) {
    std::ostringstream stream;
    stream << std::hex << std::setfill('0') << std::setw(16) << id.high << std::setw(16) << id.low;
    return stream.str();
}

template<typename Number>
bool Parse(std::string_view text, Number& value) {
    const auto end = text.data() + text.size();
    auto [p, error] = std::from_chars(text.data(), end, value);
    return error == std::errc{} && p == end && std::isfinite(value);
}

inline bool ParseUUID(std::string_view text, UUID& id) {
    if (text.size() != 32) return false;
    auto hex = [](const char* begin, uint64_t& value) {
        auto [p, error] = std::from_chars(begin, begin + 16, value, 16);
        return error == std::errc{} && p == begin + 16;
    };
    return hex(text.data(), id.high) && hex(text.data() + 16, id.low) && !id.IsNull();
}

inline bool ReadLine(std::istream& input, std::string& line) {
    if (!std::getline(input, line)) return false;
    if (!line.empty() && line.back() == '\r') line.pop_back();
    return true;
}

inline std::vector<std::string> Fields(const std::string& line, char delimiter) {
    std::vector<std::string> result;
    size_t start = 0;
    for (;;) {
        const auto end = line.find(delimiter, start);
        result.push_back(line.substr(start, end - start));
        if (end == std::string::npos) return result;
        start = end + 1;
    }
}

// Keep an earlier complete file readable on validation or write failure.
template<typename Writer>
bool Write(const std::filesystem::path& path, Writer write) {
    auto temp = path;
    temp += "." + UUIDToString(UUIDGenerator::Generate()) + ".tmp";
    std::ofstream out(temp);
    if (!out) return false;
    out.imbue(std::locale::classic());
    out << std::setprecision(std::numeric_limits<double>::max_digits10);
    const bool valid = write(out);
    out.close();
    std::error_code ec;
    if (valid && out) {
        std::filesystem::rename(temp, path, ec);
        if (!ec) return true;
    }
    std::filesystem::remove(temp, ec);
    return false;
}

} // namespace SZM::Workshop3D::Record
