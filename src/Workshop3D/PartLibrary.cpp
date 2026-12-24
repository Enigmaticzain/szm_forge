#include "PartLibrary.hpp"
#include "CADImporter.hpp"
#include "WorkshopRecord.hpp"
#include <nlohmann/json.hpp>
#include <algorithm>
#include <cctype>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <sstream>

namespace fs = std::filesystem;

namespace {

std::string ToLowerCopy(std::string value) {
    std::transform(value.begin(), value.end(), value.begin(), [](unsigned char c) {
        return static_cast<char>(std::tolower(c));
    });
    return value;
}

std::string EscapeField(std::string value) {
    std::replace(value.begin(), value.end(), '\t', ' ');
    std::replace(value.begin(), value.end(), '\n', ' ');
    std::replace(value.begin(), value.end(), '\r', ' ');
    return value;
}

using namespace SZM::Workshop3D;
using SZM::Geometry::Vector3;
using nlohmann::json;
using Record::UUIDToString;

constexpr auto Columns = "uuid\tname\tcategory\tanalysis\tmaterial\tdensity\tmass\tcolor\tsource\tpreview\treference\tdescription\tartifacts";

json Point(const Vector3& v) { return {v.x, v.y, v.z}; }

bool ReadPoint(const json& row, Vector3& point) {
    if (!row.is_array() || row.size() != 3) return false;
    point = {row.at(0).get<double>(), row.at(1).get<double>(), row.at(2).get<double>()};
    return std::isfinite(point.x) && std::isfinite(point.y) && std::isfinite(point.z);
}

bool ValidMesh(const Part& part) {
    const auto count = part.GetVertices().size();
    if (part.GetIndices().size() % 3 != 0) return false;
    for (auto i : part.GetIndices()) if (i >= count) return false;
    for (const auto* points : {&part.GetVertices(), &part.GetNormals()})
        for (const auto& p : *points)
            if (!std::isfinite(p.x) || !std::isfinite(p.y) || !std::isfinite(p.z)) return false;
    return true;
}

// Append one optional column to the legacy TSV. Never re-import arbitrary source
// files or manufacture a unit cube when an older metadata-only row has no mesh.
json MeshRecord(const Part& part) {
    json mesh{{"vertices", json::array()}, {"normals", json::array()},
              {"indices", part.GetIndices()}, {"assembly", part.GetProperties().isAssembly},
              {"min", Point(part.GetBBoxMin())}, {"max", Point(part.GetBBoxMax())}};
    for (const auto& p : part.GetVertices()) mesh["vertices"].push_back(Point(p));
    for (const auto& n : part.GetNormals()) mesh["normals"].push_back(Point(n));
    return mesh;
}

bool RestoreMesh(const json& mesh, Part& part) {
    if (!mesh.is_object() || !mesh.at("indices").is_array()) return false;
    for (auto key : {"vertices", "normals"}) {
        const auto& rows = mesh.at(key);
        if (!rows.is_array()) return false;
        auto& dest = key[0] == 'v' ? part.GetVertices() : part.GetNormals();
        for (const auto& row : rows) if (!ReadPoint(row, dest.emplace_back())) return false;
    }
    for (const auto& index : mesh.at("indices")) {
        if (!index.is_number_unsigned() || index.get<uint64_t>() >= part.GetVertices().size()) return false;
        part.GetIndices().push_back(index.get<uint32_t>());
    }
    if (!ValidMesh(part)) return false;
    Vector3 low, high;
    if (!ReadPoint(mesh.at("min"), low) || !ReadPoint(mesh.at("max"), high) ||
        low.x > high.x || low.y > high.y || low.z > high.z) return false;
    if (part.GetVertices().empty()) part.SetBounds(low, high);
    else part.CalculateBounds();
    auto props = part.GetProperties();
    props.isAssembly = mesh.at("assembly").get<bool>();
    part.SetProperties(props);
    return true;
}

} // namespace

namespace SZM::Workshop3D {

    Part::Part(const std::string& name) : m_ID(UUIDGenerator::Generate()) {
        m_Properties.name = name;
    }

    void Part::AddArtifactPath(const std::string& path) {
        if (!path.empty()) {
            m_ArtifactPaths.push_back(path);
        }
    }

    float Part::CalculateVolume() const {
        if (m_Indices.size() < 3U || m_Vertices.empty()) {
            const auto extents = m_BBoxMax - m_BBoxMin;
            return static_cast<float>(std::max(0.0, extents.x) *
                                      std::max(0.0, extents.y) *
                                      std::max(0.0, extents.z));
        }

        double volume = 0.0;
        for (size_t i = 0; i + 2U < m_Indices.size(); i += 3U) {
            const auto& p0 = m_Vertices[m_Indices[i]];
            const auto& p1 = m_Vertices[m_Indices[i + 1U]];
            const auto& p2 = m_Vertices[m_Indices[i + 2U]];
            volume += p0.Dot((p1 - p0).Cross(p2 - p0));
        }

        return static_cast<float>(std::abs(volume) / 6.0);
    }

    void Part::CalculateMass(float materialDensity) {
        m_Properties.density = materialDensity;
        m_Properties.mass = CalculateVolume() * materialDensity;
    }

    void Part::CalculateBounds() {
        if (m_Vertices.empty()) {
            SetBounds(Geometry::Vector3(0.0, 0.0, 0.0), Geometry::Vector3(0.0, 0.0, 0.0));
            return;
        }

        Geometry::Vector3 minBounds = m_Vertices.front();
        Geometry::Vector3 maxBounds = m_Vertices.front();

        for (const auto& vertex : m_Vertices) {
            minBounds.x = std::min(minBounds.x, vertex.x);
            minBounds.y = std::min(minBounds.y, vertex.y);
            minBounds.z = std::min(minBounds.z, vertex.z);

            maxBounds.x = std::max(maxBounds.x, vertex.x);
            maxBounds.y = std::max(maxBounds.y, vertex.y);
            maxBounds.z = std::max(maxBounds.z, vertex.z);
        }

        SetBounds(minBounds, maxBounds);
    }

    void Part::SetBounds(const Geometry::Vector3& minBounds, const Geometry::Vector3& maxBounds) {
        m_BBoxMin = minBounds;
        m_BBoxMax = maxBounds;

        const Geometry::Vector3 center(
            (minBounds.x + maxBounds.x) * 0.5,
            (minBounds.y + maxBounds.y) * 0.5,
            (minBounds.z + maxBounds.z) * 0.5
        );

        m_BBoxRadius = 0.0;
        if (!m_Vertices.empty()) {
            for (const auto& vertex : m_Vertices) {
                m_BBoxRadius = std::max(m_BBoxRadius, (vertex - center).Magnitude());
            }
        } else {
            const auto extents = maxBounds - minBounds;
            m_BBoxRadius = std::sqrt(extents.x * extents.x +
                                     extents.y * extents.y +
                                     extents.z * extents.z) * 0.5;
        }
    }

    bool Part::LoadFromSTEP(const std::string& filepath) {
        return fs::exists(filepath);
    }

    bool Part::LoadFromGEO(const std::string& filepath) {
        return fs::exists(filepath);
    }

    bool Part::SaveToJSON(const std::string& filepath) const {
        std::ofstream output(filepath);
        if (!output.is_open()) {
            return false;
        }

        output << "{\n"
               << "  \"id\": \"" << UUIDToString(m_ID) << "\",\n"
               << "  \"name\": \"" << EscapeField(m_Properties.name) << "\",\n"
               << "  \"category\": \"" << EscapeField(m_Properties.category) << "\",\n"
               << "  \"material\": \"" << EscapeField(m_Properties.material) << "\"\n"
               << "}\n";
        return true;
    }

    bool Part::LoadFromJSON(const std::string& filepath) {
        return fs::exists(filepath);
    }

    std::shared_ptr<Part> PartLibrary::CreatePart(const std::string& name) {
        return RegisterPart(std::make_shared<Part>(name));
    }

    std::shared_ptr<Part> PartLibrary::RegisterPart(const std::shared_ptr<Part>& part) {
        if (!part) {
            return nullptr;
        }

        const auto& props = part->GetProperties();
        const auto existing = GetPartByName(props.name);
        if (existing && existing->GetID() != part->GetID()) {
            RemovePart(existing->GetID());
        }

        m_Parts[part->GetID()] = part;
        m_NameIndex[props.name] = part->GetID();
        return part;
    }

    std::shared_ptr<Part> PartLibrary::GetPart(const UUID& id) {
        const auto found = m_Parts.find(id);
        return found != m_Parts.end() ? found->second : nullptr;
    }

    std::shared_ptr<Part> PartLibrary::GetPart(const UUID& id) const {
        const auto found = m_Parts.find(id);
        return found != m_Parts.end() ? found->second : nullptr;
    }

    std::shared_ptr<Part> PartLibrary::GetPartByName(const std::string& name) {
        const auto found = m_NameIndex.find(name);
        if (found == m_NameIndex.end()) {
            return nullptr;
        }
        return GetPart(found->second);
    }

    std::shared_ptr<Part> PartLibrary::GetPartByName(const std::string& name) const {
        const auto found = m_NameIndex.find(name);
        if (found == m_NameIndex.end()) {
            return nullptr;
        }
        return GetPart(found->second);
    }

    bool PartLibrary::RemovePart(const UUID& id) {
        const auto found = m_Parts.find(id);
        if (found == m_Parts.end()) {
            return false;
        }

        m_NameIndex.erase(found->second->GetProperties().name);
        m_Parts.erase(found);
        return true;
    }

    void PartLibrary::ClearAll() {
        m_Parts.clear();
        m_NameIndex.clear();
    }

    std::shared_ptr<Part> PartLibrary::ImportFromSTEP(const std::string& filepath) {
        return RegisterPart(CADImporter::ImportSTEP(filepath));
    }

    std::shared_ptr<Part> PartLibrary::ImportFromGEO(const std::string& filepath) {
        return RegisterPart(CADImporter::ImportGEO(filepath));
    }

    std::shared_ptr<Part> PartLibrary::ImportFromCode8(const std::string& code8Path) {
        const size_t before = m_Parts.size();
        Code8AssetManager::LoadAllExamples(code8Path, *this);
        if (m_Parts.size() <= before) {
            return nullptr;
        }
        return std::prev(m_Parts.end())->second;
    }

    std::vector<std::shared_ptr<Part>> PartLibrary::GetPartsByCategory(const std::string& category) const {
        std::vector<std::shared_ptr<Part>> parts;
        const std::string expected = ToLowerCopy(category);

        for (const auto& [id, part] : m_Parts) {
            (void)id;
            if (ToLowerCopy(part->GetProperties().category) == expected) {
                parts.push_back(part);
            }
        }

        return parts;
    }

    bool PartLibrary::SaveLibrary(const std::string& dirpath) const {
        std::error_code error;
        fs::create_directories(dirpath, error);
        if (error) {
            return false;
        }

        try {
            return Record::Write(fs::path(dirpath) / "parts.tsv", [&](std::ostream& output) {
                output << Columns << "\tmesh_v1\n";
                for (const auto& [id, part] : m_Parts) {
                    const auto& props = part->GetProperties();
                    if (!ValidMesh(*part) || !std::isfinite(props.density) || !std::isfinite(props.mass) ||
                        props.name.empty() || GetPartByName(props.name) != part) return false;
                    output << UUIDToString(id);
                    auto field = [&](const std::string& s) {
                        if (s.find_first_of("\t\r\n") != std::string::npos) return false;
                        output << '\t' << s;
                        return true;
                    };
                    if (!field(props.name) || !field(props.category) || !field(props.analysisType) ||
                        !field(props.material)) return false;
                    output << '\t' << props.density << '\t' << props.mass << '\t' << props.color;
                    if (!field(props.sourcePath) || !field(props.previewPath) || !field(props.referencePath) ||
                        !field(props.description)) return false;
                    output << '\t';
                    bool first = true;
                    for (const auto& path : part->GetArtifactPaths()) {
                        if (path.find_first_of(";\t\r\n") != std::string::npos) return false;
                        if (!first) output << ';';
                        output << path;
                        first = false;
                    }
                    output << '\t' << MeshRecord(*part).dump() << '\n';
                }
                return true;
            });
        } catch (const json::exception&) {
            return false;
        }
    }

    bool PartLibrary::LoadLibrary(const std::string& dirpath) {
        std::ifstream input(fs::path(dirpath) / "parts.tsv");
        std::string line;
        if (!Record::ReadLine(input, line)) return false;
        const bool extended = line == std::string(Columns) + "\tmesh_v1";
        if (!extended && line != Columns) return false;
        PartLibrary staged;
        while (Record::ReadLine(input, line)) {
            if (line.empty()) continue;
            const auto f = Record::Fields(line, '\t');
            if (extended ? f.size() != 14 : (f.size() != 13 && f.size() != 12)) return false;
            UUID id{};
            if (!Record::ParseUUID(f[0], id) || staged.GetPart(id) ||
                f[1].empty() || staged.GetPartByName(f[1])) return false;
            auto part = std::make_shared<Part>(f[1]);
            part->m_ID = id;
            auto& props = part->m_Properties;
            props.category = f[2];
            props.analysisType = f[3];
            props.material = f[4];
            if ((!f[5].empty() && !Record::Parse(f[5], props.density)) ||
                (!f[6].empty() && !Record::Parse(f[6], props.mass)) ||
                (!f[7].empty() && !Record::Parse(f[7], props.color))) return false;
            props.sourcePath = f[8];
            props.previewPath = f[9];
            props.referencePath = f[10];
            props.description = f[11];
            if (f.size() >= 13)
                for (const auto& path : Record::Fields(f[12], ';')) part->AddArtifactPath(path);
            if (extended) {
                try {
                    if (!RestoreMesh(json::parse(f[13]), *part)) return false;
                } catch (const json::exception&) {
                    return false;
                }
            }
            staged.RegisterPart(part);
        }
        if (!input.eof() || input.bad()) return false;
        m_Parts.swap(staged.m_Parts);
        m_NameIndex.swap(staged.m_NameIndex);
        return true;
    }

} // namespace SZM::Workshop3D
