#include "AssemblyManager.hpp"
#include "WorkshopRecord.hpp"
#include <algorithm>
#include <cctype>
#include <cmath>
#include <filesystem>
#include <fstream>
#include <iomanip>
#include <limits>
#include <sstream>

namespace fs = std::filesystem;

namespace {

constexpr double kDegreesToRadians = 3.14159265358979323846 / 180.0;
constexpr double kMinimumScale = 0.05;

using SZM::Workshop3D::Record::UUIDToString;

std::string SanitizeFilename(std::string text) {
    for (char& c : text) {
        if (!(std::isalnum(static_cast<unsigned char>(c)) || c == '-' || c == '_')) {
            c = '_';
        }
    }
    return text.empty() ? "assembly" : text;
}

SZM::Geometry::Vector3 ClampScale(const SZM::Geometry::Vector3& scale) {
    return {
        std::max(kMinimumScale, std::abs(scale.x)),
        std::max(kMinimumScale, std::abs(scale.y)),
        std::max(kMinimumScale, std::abs(scale.z))
    };
}

} // namespace

namespace SZM::Workshop3D {

    AssemblyInstance::AssemblyInstance(std::shared_ptr<Part> part)
        : m_Part(std::move(part)) {
        if (m_Part) {
            m_InstanceName = m_Part->GetProperties().name;
        }
    }

    void AssemblyInstance::SetTransform(
        const Geometry::Vector3& position,
        const Geometry::Vector3& rotation
    ) {
        m_Position = position;
        m_Rotation = rotation;
    }

    void AssemblyInstance::SetScale(const Geometry::Vector3& scale) {
        m_Scale = ClampScale(scale);
    }

    Graphics::Matrix4x4 AssemblyInstance::GetTransformMatrix() const {
        const double rx = m_Rotation.x * kDegreesToRadians;
        const double ry = m_Rotation.y * kDegreesToRadians;
        const double rz = m_Rotation.z * kDegreesToRadians;

        const double cx = std::cos(rx);
        const double sx = std::sin(rx);
        const double cy = std::cos(ry);
        const double sy = std::sin(ry);
        const double cz = std::cos(rz);
        const double sz = std::sin(rz);
        const Geometry::Vector3 scale = ClampScale(m_Scale);

        Graphics::Matrix4x4 matrix;
        matrix.m[0] = static_cast<float>(cy * cz * scale.x);
        matrix.m[1] = static_cast<float>((sx * sy * cz + cx * sz) * scale.x);
        matrix.m[2] = static_cast<float>((-cx * sy * cz + sx * sz) * scale.x);
        matrix.m[3] = 0.0f;

        matrix.m[4] = static_cast<float>(-cy * sz * scale.y);
        matrix.m[5] = static_cast<float>((-sx * sy * sz + cx * cz) * scale.y);
        matrix.m[6] = static_cast<float>((cx * sy * sz + sx * cz) * scale.y);
        matrix.m[7] = 0.0f;

        matrix.m[8] = static_cast<float>(sy * scale.z);
        matrix.m[9] = static_cast<float>(-sx * cy * scale.z);
        matrix.m[10] = static_cast<float>(cx * cy * scale.z);
        matrix.m[11] = 0.0f;

        matrix.m[12] = static_cast<float>(m_Position.x);
        matrix.m[13] = static_cast<float>(m_Position.y);
        matrix.m[14] = static_cast<float>(m_Position.z);
        matrix.m[15] = 1.0f;
        return matrix;
    }

    Geometry::Vector3 AssemblyInstance::GetScaledBBoxMin() const {
        if (!m_Part) {
            return Geometry::Vector3(0.0, 0.0, 0.0);
        }

        const Geometry::Vector3 scale = ClampScale(m_Scale);
        const auto& minBounds = m_Part->GetBBoxMin();
        return {
            minBounds.x * scale.x,
            minBounds.y * scale.y,
            minBounds.z * scale.z
        };
    }

    Geometry::Vector3 AssemblyInstance::GetScaledBBoxMax() const {
        if (!m_Part) {
            return Geometry::Vector3(0.0, 0.0, 0.0);
        }

        const Geometry::Vector3 scale = ClampScale(m_Scale);
        const auto& maxBounds = m_Part->GetBBoxMax();
        return {
            maxBounds.x * scale.x,
            maxBounds.y * scale.y,
            maxBounds.z * scale.z
        };
    }

    Geometry::Vector3 AssemblyInstance::GetScaledSize() const {
        return GetScaledBBoxMax() - GetScaledBBoxMin();
    }

    double AssemblyInstance::GetScaledMass() const {
        if (!m_Part) {
            return 0.0;
        }

        const Geometry::Vector3 scale = ClampScale(m_Scale);
        return static_cast<double>(m_Part->GetMass()) * scale.x * scale.y * scale.z;
    }

    double AssemblyInstance::GetScaledRadius() const {
        if (!m_Part) {
            return 0.0;
        }

        const Geometry::Vector3 scale = ClampScale(m_Scale);
        return m_Part->GetBBoxRadius() * std::max({ scale.x, scale.y, scale.z });
    }

    Assembly::Assembly(const std::string& name)
        : m_ID(UUIDGenerator::Generate()), m_Name(name) {
    }

    uint32_t Assembly::AddInstance(std::shared_ptr<Part> part, const std::string& instanceName) {
        if (!part || m_NextInstanceId == UINT32_MAX) {
            return 0U;
        }

        const uint32_t id = m_NextInstanceId++;
        auto instance = std::make_shared<AssemblyInstance>(part);
        if (!instanceName.empty()) {
            instance->SetInstanceName(instanceName);
        } else {
            instance->SetInstanceName(part->GetProperties().name + " #" + std::to_string(id));
        }

        m_Instances[id] = instance;
        return id;
    }

    std::shared_ptr<AssemblyInstance> Assembly::GetInstance(uint32_t instanceId) {
        const auto found = m_Instances.find(instanceId);
        return found != m_Instances.end() ? found->second : nullptr;
    }

    std::shared_ptr<const AssemblyInstance> Assembly::GetInstance(uint32_t instanceId) const {
        const auto found = m_Instances.find(instanceId);
        return found != m_Instances.end() ? found->second : nullptr;
    }

    bool Assembly::RemoveInstance(uint32_t instanceId) {
        const auto found = m_Instances.find(instanceId);
        if (found == m_Instances.end()) {
            return false;
        }

        for (const auto& [id, instance] : m_Instances) {
            if (id == instanceId) instance->m_Constraints.clear();
            else std::erase_if(instance->m_Constraints, [instanceId](const auto& edge) {
                return edge.first == instanceId;
            });
        }
        m_Instances.erase(found);
        m_Constraints.erase(
            std::remove_if(
                m_Constraints.begin(),
                m_Constraints.end(),
                [instanceId](const auto& constraint) {
                    return std::get<0>(constraint) == instanceId ||
                           std::get<1>(constraint) == instanceId;
                }
            ),
            m_Constraints.end()
        );
        return true;
    }

    void Assembly::ClearInstances() {
        for (const auto& entry : m_Instances) entry.second->m_Constraints.clear();
        m_Instances.clear();
        m_Constraints.clear();
        m_NextInstanceId = 1U;
    }

    std::vector<uint32_t> Assembly::GetInstancesByPart(const UUID& partId) const {
        std::vector<uint32_t> ids;
        for (const auto& [instanceId, instance] : m_Instances) {
            if (instance->GetPart() && instance->GetPart()->GetID() == partId) {
                ids.push_back(instanceId);
            }
        }
        return ids;
    }

    Geometry::Vector3 Assembly::CalculateCenterOfMass() const {
        if (m_Instances.empty()) {
            return Geometry::Vector3(0.0, 0.0, 0.0);
        }

        Geometry::Vector3 weighted(0.0, 0.0, 0.0);
        double totalMass = 0.0;
        for (const auto& [id, instance] : m_Instances) {
            (void)id;
            const double mass = std::max(0.001, instance->GetScaledMass());
            weighted = weighted + (instance->GetPosition() * mass);
            totalMass += mass;
        }

        if (totalMass <= 0.0) {
            return Geometry::Vector3(0.0, 0.0, 0.0);
        }

        return weighted * (1.0 / totalMass);
    }

    float Assembly::CalculateTotalMass() const {
        float totalMass = 0.0f;
        for (const auto& [id, instance] : m_Instances) {
            (void)id;
            totalMass += static_cast<float>(instance->GetScaledMass());
        }
        return totalMass;
    }

    void Assembly::CalculateBounds(Geometry::Vector3& minBounds, Geometry::Vector3& maxBounds) const {
        if (m_Instances.empty()) {
            minBounds = Geometry::Vector3(0.0, 0.0, 0.0);
            maxBounds = Geometry::Vector3(0.0, 0.0, 0.0);
            return;
        }

        const double maxValue = std::numeric_limits<double>::max();
        minBounds = Geometry::Vector3(maxValue, maxValue, maxValue);
        maxBounds = Geometry::Vector3(-maxValue, -maxValue, -maxValue);

        for (const auto& [instanceId, instance] : m_Instances) {
            (void)instanceId;
            const auto& position = instance->GetPosition();
            const auto partMin = instance->GetScaledBBoxMin();
            const auto partMax = instance->GetScaledBBoxMax();

            minBounds.x = std::min(minBounds.x, position.x + partMin.x);
            minBounds.y = std::min(minBounds.y, position.y + partMin.y);
            minBounds.z = std::min(minBounds.z, position.z + partMin.z);

            maxBounds.x = std::max(maxBounds.x, position.x + partMax.x);
            maxBounds.y = std::max(maxBounds.y, position.y + partMax.y);
            maxBounds.z = std::max(maxBounds.z, position.z + partMax.z);
        }
    }

    bool Assembly::AddConstraint(uint32_t instance1, uint32_t instance2, const std::string& type) {
        auto source = GetInstance(instance1);
        if (!source || !GetInstance(instance2) || instance1 == instance2 ||
            type.find_first_not_of(" \t") == std::string::npos ||
            type.find_first_of("|\r\n") != std::string::npos) return false;
        auto& local = source->m_Constraints;
        if (std::find(local.begin(), local.end(), std::make_pair(instance2, type)) != local.end())
            return false;
        m_Constraints.emplace_back(instance1, instance2, type);
        try {
            local.emplace_back(instance2, type);
        } catch (...) {
            m_Constraints.pop_back();
            throw;
        }
        return true;
    }

    bool Assembly::SaveToJSON(const std::string& filepath, const PartLibrary& library) const {
        return Record::Write(filepath, [&](std::ostream& output) {
            if (m_Name.find_first_of("\t\r\n") != std::string::npos) return false;
            output << "ASSEMBLY|" << UUIDToString(m_ID) << '|' << m_Name << '\n';
            for (const auto& [id, instance] : m_Instances) {
                const auto& part = instance->GetPart();
                const auto& name = instance->GetInstanceName();
                if (!part || library.GetPart(part->GetID()) != part || name.find_first_of("|\r\n") != std::string::npos)
                    return false;
                output << "INSTANCE|" << id << '|' << UUIDToString(part->GetID()) << '|' << name;
                for (const auto& v : {instance->GetPosition(), instance->GetRotation(), instance->GetScale()}) {
                    if (!std::isfinite(v.x) || !std::isfinite(v.y) || !std::isfinite(v.z)) return false;
                    output << '|' << v.x << '|' << v.y << '|' << v.z;
                }
                output << '|' << instance->IsVisible() << '\n';
            }
            for (const auto& [a, b, type] : m_Constraints) {
                if (!GetInstance(a) || !GetInstance(b) || a == b || type.empty() ||
                    type.find_first_of("|\r\n") != std::string::npos) return false;
                output << "CONSTRAINT|" << a << '|' << b << '|' << type << '\n';
            }
            // Older readers ignore this row. Deleted occurrence IDs stay retired on restart.
            output << "NEXT|" << m_NextInstanceId << '\n';
            return true;
        });
    }

    bool Assembly::LoadFromJSON(const std::string& filepath, const PartLibrary& library) {
        std::ifstream input(filepath);
        std::string line;
        if (!Record::ReadLine(input, line) || line.rfind("ASSEMBLY|", 0) != 0 ||
            line.size() < 42 || line[41] != '|') return false;
        Assembly staged(line.substr(42));
        if (!Record::ParseUUID(line.substr(9, 32), staged.m_ID)) return false;

        uint32_t next = 0;
        std::vector<std::tuple<uint32_t, uint32_t, std::string>> constraints;
        while (Record::ReadLine(input, line)) {
            if (line.empty()) continue;
            const auto f = Record::Fields(line, '|');
            if (f[0] == "INSTANCE") {
                // V1 records may omit rz, visibility or all three scale factors.
                if (f.size() < 9 || f.size() == 12 || f.size() > 14) return false;
                UUID partId{};
                uint32_t id{};
                if (!Record::Parse(f[1], id) || !id || id == UINT32_MAX || staged.GetInstance(id) ||
                    !Record::ParseUUID(f[2], partId)) return false;
                const auto part = library.GetPart(partId);
                if (!part) return false;
                const bool hasScale = f.size() >= 13;
                const size_t end = hasScale ? 13 : std::min<size_t>(10, f.size());
                double values[9]{0,0,0, 0,0,0, 1,1,1};
                for (size_t i = 4; i < end; ++i)
                    if (!Record::Parse(f[i], values[i-4])) return false;
                if (f.size() > end && f[end] != "0" && f[end] != "1") return false;
                auto instance = std::make_shared<AssemblyInstance>(part);
                instance->SetInstanceName(f[3]);
                instance->SetTransform({values[0],values[1],values[2]}, {values[3],values[4],values[5]});
                instance->SetScale({values[6],values[7],values[8]});
                instance->SetVisible(f.size() == end || f[end] == "1");
                staged.m_Instances.emplace(id, instance);
                staged.m_NextInstanceId = std::max(staged.m_NextInstanceId, id + 1U);
            } else if (f[0] == "CONSTRAINT") {
                uint32_t a{}, b{};
                if (f.size() != 4 || !Record::Parse(f[1], a) || !Record::Parse(f[2], b) ||
                    a == b || f[3].empty()) return false;
                constraints.emplace_back(a, b, f[3]);
            } else if (f[0] == "NEXT") {
                if (next || f.size() != 2 || !Record::Parse(f[1], next) || !next) return false;
            } else return false;
        }
        if (input.bad() || !input.eof() || (next && next < staged.m_NextInstanceId)) return false;
        if (next) staged.m_NextInstanceId = next;
        for (const auto& [a, b, type] : constraints) {
            if (!staged.AddConstraint(a, b, type)) return false;
        }
        m_ID = staged.m_ID;
        m_Name.swap(staged.m_Name);
        m_Instances.swap(staged.m_Instances);
        m_Constraints.swap(staged.m_Constraints);
        m_NextInstanceId = staged.m_NextInstanceId;
        return true;
    }

    std::shared_ptr<Assembly> AssemblyManager::CreateAssembly(const std::string& name) {
        auto assembly = std::make_shared<Assembly>(name);
        m_Assemblies[assembly->GetID()] = assembly;
        m_NameIndex[name] = assembly->GetID();

        if (m_ActiveAssemblyId.IsNull()) {
            m_ActiveAssemblyId = assembly->GetID();
        }
        return assembly;
    }

    std::shared_ptr<Assembly> AssemblyManager::GetAssembly(const UUID& id) {
        const auto found = m_Assemblies.find(id);
        return found != m_Assemblies.end() ? found->second : nullptr;
    }

    std::shared_ptr<const Assembly> AssemblyManager::GetAssembly(const UUID& id) const {
        const auto found = m_Assemblies.find(id);
        return found != m_Assemblies.end() ? found->second : nullptr;
    }

    std::shared_ptr<Assembly> AssemblyManager::GetAssemblyByName(const std::string& name) {
        const auto found = m_NameIndex.find(name);
        if (found == m_NameIndex.end()) {
            return nullptr;
        }
        return GetAssembly(found->second);
    }

    bool AssemblyManager::RemoveAssembly(const UUID& id) {
        const auto found = m_Assemblies.find(id);
        if (found == m_Assemblies.end()) {
            return false;
        }

        m_NameIndex.erase(found->second->GetName());
        m_Assemblies.erase(found);

        if (m_ActiveAssemblyId == id) {
            m_ActiveAssemblyId = m_Assemblies.empty() ? UUID::Null() : m_Assemblies.begin()->first;
        }
        return true;
    }

    std::shared_ptr<Assembly> AssemblyManager::GetActiveAssembly() {
        return GetAssembly(m_ActiveAssemblyId);
    }

    std::shared_ptr<const Assembly> AssemblyManager::GetActiveAssembly() const {
        return GetAssembly(m_ActiveAssemblyId);
    }

    bool AssemblyManager::SaveAllAssemblies(const std::string& dirpath, const PartLibrary& library) const {
        std::error_code error;
        fs::create_directories(dirpath, error);
        if (error) {
            return false;
        }

        if (!GetActiveAssembly()) return false;
        return Record::Write(fs::path(dirpath) / "assemblies.tsv", [&](std::ostream& manifest) {
            manifest << "uuid\tname\tfile\tactive\n";
            for (const auto& [id, assembly] : m_Assemblies) {
                const std::string filename = SanitizeFilename(assembly->GetName()) + "_" + UUIDToString(id) + ".asm";
                if (!assembly->SaveToJSON((fs::path(dirpath) / filename).string(), library)) return false;
                manifest << UUIDToString(id) << '\t' << assembly->GetName() << '\t'
                         << filename << '\t' << (m_ActiveAssemblyId == id) << '\n';
            }
            return true;
        });
    }

    bool AssemblyManager::LoadAllAssemblies(const std::string& dirpath, const PartLibrary& library) {
        std::ifstream manifest(fs::path(dirpath) / "assemblies.tsv");
        std::string line;
        if (!Record::ReadLine(manifest, line) || line != "uuid\tname\tfile\tactive") return false;
        AssemblyManager staged;
        while (Record::ReadLine(manifest, line)) {
            if (line.empty()) continue;
            auto f = Record::Fields(line, '\t');
            UUID id{};
            if (f.size() != 4 || !Record::ParseUUID(f[0], id) || staged.GetAssembly(id) ||
                staged.GetAssemblyByName(f[1]) || f[2].empty() || fs::path(f[2]).has_parent_path() ||
                (f[3] != "0" && f[3] != "1")) return false;
            auto assembly = std::make_shared<Assembly>(f[1]);
            if (!assembly->LoadFromJSON((fs::path(dirpath) / f[2]).string(), library) ||
                assembly->GetID() != id || assembly->GetName() != f[1]) return false;
            staged.m_Assemblies.emplace(id, assembly);
            staged.m_NameIndex.emplace(f[1], id);
            if (f[3] == "1") {
                if (!staged.m_ActiveAssemblyId.IsNull()) return false;
                staged.m_ActiveAssemblyId = id;
            }
        }
        if (manifest.bad() || !manifest.eof() || staged.m_Assemblies.empty()) return false;
        if (staged.m_ActiveAssemblyId.IsNull()) staged.m_ActiveAssemblyId = staged.m_Assemblies.begin()->first;
        m_Assemblies.swap(staged.m_Assemblies);
        m_NameIndex.swap(staged.m_NameIndex);
        m_ActiveAssemblyId = staged.m_ActiveAssemblyId;
        return true;
    }

} // namespace SZM::Workshop3D
