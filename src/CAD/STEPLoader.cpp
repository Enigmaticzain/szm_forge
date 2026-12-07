#include "STEPLoader.hpp"

#include <algorithm>
#include <cctype>
#include <fstream>
#include <iostream>
#include <sstream>

#include <httplib.h>
#include <nlohmann/json.hpp>

namespace SZM::CAD {

namespace {

std::string Section(const std::string& text, const std::string& keyword) {
    const size_t position = text.find(keyword);
    if (position == std::string::npos) {
        return {};
    }
    const size_t open = text.find('(', position);
    const size_t close = text.find(')', open == std::string::npos ? position : open);
    if (open == std::string::npos) {
        return {};
    }
    return text.substr(open, (close == std::string::npos ? text.size() : close + 1) - open);
}

std::vector<std::string> QuotedFields(const std::string& section) {
    std::vector<std::string> fields;
    size_t cursor = 0;
    while (true) {
        const size_t first = section.find('\'', cursor);
        if (first == std::string::npos) break;
        const size_t second = section.find('\'', first + 1);
        if (second == std::string::npos) break;
        fields.push_back(section.substr(first + 1, second - first - 1));
        cursor = second + 1;
    }
    return fields;
}

} // namespace

STEPLoader::StepMetadata STEPLoader::ParseHeader(const std::string& filePath) {
    StepMetadata metadata;
    std::ifstream file(filePath, std::ios::binary);
    if (!file) {
        metadata.error = "cannot open STEP file";
        return metadata;
    }

    std::ostringstream buffer;
    buffer << file.rdbuf();
    const std::string text = buffer.str();
    if (text.rfind("ISO-10303-21", 0) != 0) {
        metadata.error = "file does not start with ISO-10303-21";
        return metadata;
    }

    const size_t headerEnd = text.find("ENDSEC");
    const std::string header = headerEnd == std::string::npos ? text : text.substr(0, headerEnd);

    if (const std::string schema = Section(header, "FILE_SCHEMA"); !schema.empty()) {
        const auto fields = QuotedFields(schema);
        if (!fields.empty()) metadata.schema = fields.front();
    }
    if (const std::string name = Section(header, "FILE_NAME"); !name.empty()) {
        const auto fields = QuotedFields(name);
        if (fields.size() > 0) metadata.fileName = fields[0];
        if (fields.size() > 1) metadata.timestamp = fields[1];
        if (fields.size() > 2) metadata.author = fields[2];
        if (fields.size() > 3) metadata.organization = fields[3];
    }

    // Entity count is the number of instance identifiers (#123 = ...).
    metadata.entityCount = static_cast<uint32_t>(
        std::count_if(text.begin(), text.end(), [](char c) { return c == '#'; }));

    std::string lowered = text;
    std::transform(lowered.begin(), lowered.end(), lowered.begin(),
                   [](unsigned char c) { return static_cast<char>(std::tolower(c)); });
    metadata.units = (lowered.find("milli") != std::string::npos) ? "mm" : "unknown";
    return metadata;
}

namespace {

STEPAssemblyNode JsonToNode(const nlohmann::json& json) {
    STEPAssemblyNode node;
    node.id       = json.value("id", "");
    node.name     = json.value("name", "");
    node.isCyclic = json.value("cyclic", false);
    if (json.contains("children") && json["children"].is_array()) {
        for (const auto& child : json["children"]) {
            node.children.push_back(JsonToNode(child));
        }
    }
    return node;
}

} // namespace

STEPAssemblyNode STEPLoader::ParseAssembly(const std::string& filePath, uint16_t bridgePort) {
    STEPAssemblyNode root;
    try {
        httplib::Client client("127.0.0.1", static_cast<int>(bridgePort));
        client.set_connection_timeout(5);
        client.set_read_timeout(60);

        const nlohmann::json body = {{"file_path", filePath}};
        auto response = client.Post("/step/assembly/parse", body.dump(), "application/json");
        if (!response || response->status != 200) {
            std::cerr << "[STEPLoader] Bridge unreachable for assembly parse\n";
            return root;
        }
        const auto payload = nlohmann::json::parse(response->body);
        if (payload.value("status", "") == "success" && payload.contains("tree")) {
            const auto& tree = payload["tree"];
            root.id   = tree.value("id", "root");
            root.name = tree.value("name", "");
            if (root.name.empty()) {
                root.name = "Assembly";
            }
            if (tree.contains("children")) {
                for (const auto& child : tree["children"]) {
                    root.children.push_back(JsonToNode(child));
                }
            }
            std::cout << "[STEPLoader] Assembly parsed: " << payload.value("part_count", 0)
                      << " parts, engine=" << payload.value("engine", "?") << "\n";
        }
    } catch (const std::exception& e) {
        std::cerr << "[STEPLoader] ParseAssembly error: " << e.what() << "\n";
    }
    return root;
}

} // namespace SZM::CAD
