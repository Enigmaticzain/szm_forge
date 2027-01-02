#include "MachineLearningSystem.hpp"

#include "Simulation/SimulationEngine.hpp"
#include "Scene/Scene.hpp"
#include "Scene/Components.hpp"

#include <algorithm>
#include <array>
#include <cctype>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <stdexcept>
#include <string>
#include <system_error>

namespace SZM::AI::Machines {
namespace {

constexpr const char* kTrainingUnavailable =
    "AI machine learning is unavailable: no validated training provider is configured.";
constexpr const char* kGenerationUnavailable =
    "AI machine generation is unavailable: no validated model or project-specific design provider is configured.";
constexpr const char* kCadUnavailable =
    "CAD geometry extraction is unavailable: no validated CAD kernel is configured.";

[[noreturn]] void ThrowTrainingUnavailable() { throw std::runtime_error(kTrainingUnavailable); }
[[noreturn]] void ThrowGenerationUnavailable() { throw std::runtime_error(kGenerationUnavailable); }

std::string Lower(std::string value) {
    std::transform(value.begin(), value.end(), value.begin(), [](unsigned char c) {
        return static_cast<char>(std::tolower(c));
    });
    return value;
}

const json& RequireObject(const json& value, const std::string& context) {
    if (!value.is_object()) throw std::runtime_error(context + " must be an object");
    return value;
}

std::string RequiredString(const json& object, const char* key, bool allowEmpty = false) {
    if (!object.is_object() || !object.contains(key) || !object[key].is_string()) {
        throw std::runtime_error(std::string(key) + " must be a string");
    }
    const auto value = object[key].get<std::string>();
    if (!allowEmpty && value.empty()) throw std::runtime_error(std::string(key) + " must not be empty");
    return value;
}

std::string OptionalString(const json& object, const char* key, const std::string& fallback = "") {
    if (!object.contains(key)) return fallback;
    return RequiredString(object, key, true);
}

float RequiredFiniteNumber(const json& object, const char* key) {
    if (!object.is_object() || !object.contains(key) || !object[key].is_number()) {
        throw std::runtime_error(std::string(key) + " must be a finite number");
    }
    const float value = object[key].get<float>();
    if (!std::isfinite(value)) throw std::runtime_error(std::string(key) + " must be finite");
    return value;
}

std::vector<std::string> StringArray(const json& object, const char* key, bool required) {
    if (!object.contains(key)) {
        if (required) throw std::runtime_error(std::string(key) + " is required");
        return {};
    }
    if (!object[key].is_array()) throw std::runtime_error(std::string(key) + " must be an array");
    std::vector<std::string> result;
    for (const auto& item : object[key]) {
        if (!item.is_string()) throw std::runtime_error(std::string(key) + " entries must be strings");
        result.push_back(item.get<std::string>());
    }
    return result;
}

void RejectRemoteAiClaimsInValue(const json& value) {
    if (value.is_array()) {
        for (const auto& item : value) {
            if (item.is_object() || item.is_array()) RejectRemoteAiClaimsInValue(item);
        }
        return;
    }
    RequireObject(value, "machine specification DTO");
    if (value.contains("confidence") && !value["confidence"].is_null()) {
        throw std::runtime_error("Remote AI confidence is not accepted without a validated provider");
    }
    if (value.contains("is_validated")) {
        if (!value["is_validated"].is_boolean()) {
            throw std::runtime_error("is_validated must be a boolean");
        }
        if (value["is_validated"].get<bool>()) {
            throw std::runtime_error("Remote AI validation claims are not accepted");
        }
    }
    for (const auto& item : value) {
        if (item.is_object() || item.is_array()) RejectRemoteAiClaimsInValue(item);
    }
}

void RejectRemoteAiClaims(const json& value) {
    RequireObject(value, "machine specification");
    RejectRemoteAiClaimsInValue(value);
}

MachineType MachineTypeFromString(const std::string& raw) {
    const auto type = Lower(raw);
    if (type == "generic") return MachineType::GENERIC;
    if (type == "cnc_mill" || type == "cncmill" || type == "mill" || type == "milling_machine") return MachineType::CNC_MILL;
    if (type == "cnc_lathe" || type == "lathe") return MachineType::CNC_LATHE;
    if (type == "printer_3d" || type == "3d_printer" || type == "printer") return MachineType::PRINTER_3D;
    if (type == "laser_cutter") return MachineType::LASER_CUTTER;
    if (type == "plasma_cutter") return MachineType::PLASMA_CUTTER;
    if (type == "robot_arm" || type == "robotarm" || type == "robotic_arm") return MachineType::ROBOT_ARM;
    if (type == "conveyor") return MachineType::CONVEYOR;
    if (type == "press") return MachineType::PRESS;
    if (type == "injector") return MachineType::INJECTOR;
    if (type == "custom") return MachineType::CUSTOM;
    throw std::runtime_error("Unknown machine type: " + raw);
}

std::string MachineTypeToString(MachineType type) {
    switch (type) {
        case MachineType::GENERIC: return "generic";
        case MachineType::CNC_MILL: return "cnc_mill";
        case MachineType::CNC_LATHE: return "cnc_lathe";
        case MachineType::PRINTER_3D: return "printer_3d";
        case MachineType::LASER_CUTTER: return "laser_cutter";
        case MachineType::PLASMA_CUTTER: return "plasma_cutter";
        case MachineType::ROBOT_ARM: return "robot_arm";
        case MachineType::CONVEYOR: return "conveyor";
        case MachineType::PRESS: return "press";
        case MachineType::INJECTOR: return "injector";
        case MachineType::CUSTOM: return "custom";
    }
    return "custom";
}

MachineComponent MachineComponentFromString(const std::string& raw) {
    const auto type = Lower(raw);
    if (type == "frame" || type == "base" || type == "bed") return MachineComponent::FRAME;
    if (type == "motor" || type == "joint" || type == "actuator") return MachineComponent::MOTOR;
    if (type == "spindle" || type == "headstock") return MachineComponent::SPINDLE;
    if (type == "linear_motion" || type == "linear" || type == "table" || type == "axis" || type == "gantry") return MachineComponent::LINEARMOTION;
    if (type == "gearbox") return MachineComponent::GEARBOX;
    if (type == "pump") return MachineComponent::PUMP;
    if (type == "valve") return MachineComponent::VALVE;
    if (type == "sensor") return MachineComponent::SENSOR;
    if (type == "controller") return MachineComponent::CONTROLLER;
    if (type == "cooling") return MachineComponent::COOLING;
    if (type == "electrical") return MachineComponent::ELECTRICAL;
    if (type == "custom") return MachineComponent::CUSTOM;
    throw std::runtime_error("Unknown machine component type: " + raw);
}

std::string MachineComponentToString(MachineComponent type) {
    switch (type) {
        case MachineComponent::FRAME: return "frame";
        case MachineComponent::MOTOR: return "motor";
        case MachineComponent::SPINDLE: return "spindle";
        case MachineComponent::LINEARMOTION: return "linear_motion";
        case MachineComponent::GEARBOX: return "gearbox";
        case MachineComponent::PUMP: return "pump";
        case MachineComponent::VALVE: return "valve";
        case MachineComponent::SENSOR: return "sensor";
        case MachineComponent::CONTROLLER: return "controller";
        case MachineComponent::COOLING: return "cooling";
        case MachineComponent::ELECTRICAL: return "electrical";
        case MachineComponent::CUSTOM: return "custom";
    }
    return "custom";
}

SimulationCapability CapabilityFromString(const std::string& raw) {
    const auto value = Lower(raw);
    if (value == "kinematics") return SimulationCapability::KINEMATICS;
    if (value == "dynamics") return SimulationCapability::DYNAMICS;
    if (value == "thermal") return SimulationCapability::THERMAL;
    if (value == "structural") return SimulationCapability::STRUCTURAL;
    if (value == "fluids") return SimulationCapability::FLUIDS;
    if (value == "electrical") return SimulationCapability::ELECTRICAL;
    if (value == "control_system" || value == "control") return SimulationCapability::CONTROL_SYSTEM;
    throw std::runtime_error("Unknown simulation capability: " + raw);
}

std::string CapabilityToString(SimulationCapability capability) {
    switch (capability) {
        case SimulationCapability::KINEMATICS: return "kinematics";
        case SimulationCapability::DYNAMICS: return "dynamics";
        case SimulationCapability::THERMAL: return "thermal";
        case SimulationCapability::STRUCTURAL: return "structural";
        case SimulationCapability::FLUIDS: return "fluids";
        case SimulationCapability::ELECTRICAL: return "electrical";
        case SimulationCapability::CONTROL_SYSTEM: return "control_system";
    }
    return "control_system";
}

std::array<float, 3> ComponentPosition(const MachineComponentSpec& component, size_t index) {
    const float i = static_cast<float>(index);
    switch (component.type) {
        case MachineComponent::FRAME: return {0.0f, 0.0f, 0.0f};
        case MachineComponent::SPINDLE: return {0.0f, 0.0f, 1.1f};
        case MachineComponent::LINEARMOTION: return {0.4f * i, 0.0f, 0.45f};
        case MachineComponent::MOTOR: return {0.0f, 0.0f, 0.3f + 0.25f * i};
        default: return {0.3f * i, 0.0f, 0.2f * i};
    }
}

std::string ComponentMeshId(MachineComponent type) {
    return type == MachineComponent::SPINDLE || type == MachineComponent::MOTOR
        ? "primitive_cylinder" : "primitive_cube";
}

} // namespace

MachineLearningSystem& MachineLearningSystem::GetInstance() {
    static MachineLearningSystem instance;
    return instance;
}

std::string MachineLearningSystem::ResolveMachineDataDirectory(bool installedOnly) {
    namespace fs = std::filesystem;
    std::vector<fs::path> candidates;
    if (const char* overridePath = std::getenv("SZM_MACHINE_DATA_DIR"); !installedOnly && overridePath && *overridePath) {
        candidates.emplace_back(overridePath);
    }
    fs::path executableDirectory;
#if defined(__linux__)
    std::error_code linkError;
    const auto executable = fs::read_symlink("/proc/self/exe", linkError);
    if (!linkError) executableDirectory = executable.parent_path();
#endif
    if (!executableDirectory.empty()) {
        candidates.push_back(executableDirectory / "machine_data");
        candidates.push_back(executableDirectory.parent_path() / "machine_data");
        candidates.push_back(executableDirectory.parent_path() / "share" / "szm_forge" / "machine_data");
    }
    std::error_code cwdError;
    const auto cwd = fs::current_path(cwdError);
    if (!installedOnly && !cwdError) candidates.push_back(cwd / "machine_data");
    for (const auto& candidate : candidates) {
        std::error_code existsError;
        if (fs::is_directory(candidate, existsError)) {
            std::error_code canonicalError;
            const auto canonical = fs::weakly_canonical(candidate, canonicalError);
            return (canonicalError ? candidate : canonical).string();
        }
    }
    return {};
}

std::string MachineLearningSystem::ResolveLearnedPatternsPath() {
    namespace fs = std::filesystem;
    fs::path dataHome;
    if (const char* xdg = std::getenv("XDG_DATA_HOME"); xdg && *xdg) {
        dataHome = xdg;
    } else if (const char* home = std::getenv("HOME"); home && *home) {
        dataHome = fs::path(home) / ".local" / "share";
    } else {
        return {};
    }
    dataHome /= "szm-forge";
    std::error_code ec;
    fs::create_directories(dataHome, ec);
    if (ec) return {};
    return (dataHome / "machine_learning_patterns.json").string();
}

void MachineLearningSystem::Initialize() {
    m_IsInitialized = true;
    // Do not auto-ingest illustrative data or run learning at startup.
}

void MachineLearningSystem::Shutdown() { m_IsInitialized = false; }

MachineSpecification MachineLearningSystem::ParseMachineSpecification(
    const json& specData, const std::string& sourceFile) {
    RequireObject(specData, "machine specification");
    RejectRemoteAiClaims(specData);
    MachineSpecification spec;
    spec.id = RequiredString(specData, "id");
    spec.name = RequiredString(specData, "name");
    spec.manufacturer = OptionalString(specData, "manufacturer", "Unknown");
    spec.model = OptionalString(specData, "model");
    spec.source_file = sourceFile;

    if (!specData.contains("machine_type") && !specData.contains("type")) {
        throw std::runtime_error("machine_type or type is required");
    }
    if (specData.contains("machine_type") && specData.contains("type") &&
        specData["machine_type"] != specData["type"]) {
        throw std::runtime_error("machine_type and type must agree");
    }
    const auto& typeValue = specData.contains("machine_type") ? specData["machine_type"] : specData["type"];
    if (!typeValue.is_string()) throw std::runtime_error("machine_type must be a string");
    spec.type = MachineTypeFromString(typeValue.get<std::string>());

    if (!specData.contains("components") || !specData["components"].is_array()) {
        throw std::runtime_error("components must be an array");
    }
    for (const auto& component : specData["components"]) {
        RequireObject(component, "component");
        MachineComponentSpec componentSpec;
        componentSpec.id = RequiredString(component, "id");
        componentSpec.name = RequiredString(component, "name");
        componentSpec.type = MachineComponentFromString(RequiredString(component, "type"));
        componentSpec.compatible_with = StringArray(component, "compatible_with", false);
        if (component.contains("parameters")) {
            if (!component["parameters"].is_array()) throw std::runtime_error("parameters must be an array");
            for (const auto& parameter : component["parameters"]) {
                RequireObject(parameter, "parameter");
                MachineParameter parsed;
                parsed.name = RequiredString(parameter, "name");
                parsed.category = OptionalString(parameter, "category", "general");
                parsed.unit = OptionalString(parameter, "unit");
                parsed.description = OptionalString(parameter, "description");
                parsed.min_value = RequiredFiniteNumber(parameter, "min");
                parsed.max_value = RequiredFiniteNumber(parameter, "max");
                parsed.default_value = RequiredFiniteNumber(parameter, "default");
                parsed.current_value = parameter.contains("current")
                    ? RequiredFiniteNumber(parameter, "current") : parsed.default_value;
                if (parsed.min_value > parsed.max_value ||
                    parsed.default_value < parsed.min_value || parsed.default_value > parsed.max_value ||
                    parsed.current_value < parsed.min_value || parsed.current_value > parsed.max_value) {
                    throw std::runtime_error("parameter values must be ordered and within min/max");
                }
                componentSpec.parameters.push_back(parsed);
            }
        }
        spec.components.push_back(std::move(componentSpec));
    }

    for (const auto& capability : StringArray(specData, "capabilities", false)) {
        spec.capabilities.push_back(CapabilityFromString(capability));
    }
    if (specData.contains("specifications")) {
        RequireObject(specData["specifications"], "specifications");
        for (const auto& [key, value] : specData["specifications"].items()) {
            if (!value.is_string() && !value.is_number() && !value.is_boolean()) {
                throw std::runtime_error("specification values must be scalar");
            }
            spec.specifications[key] = value.is_string() ? value.get<std::string>() : value.dump();
        }
    }
    spec.tags = StringArray(specData, "tags", false);
    return spec;
}

json MachineLearningSystem::GeneratedMachineToJson(const GeneratedMachine& machine) {
    json spec;
    spec["id"] = machine.specification.id;
    spec["name"] = machine.specification.name;
    spec["manufacturer"] = machine.specification.manufacturer;
    spec["model"] = machine.specification.model;
    spec["machine_type"] = MachineTypeToString(machine.type);
    spec["components"] = json::array();
    for (const auto& component : machine.specification.components) {
        json item;
        item["id"] = component.id;
        item["name"] = component.name;
        item["type"] = MachineComponentToString(component.type);
        item["compatible_with"] = component.compatible_with;
        item["parameters"] = json::array();
        for (const auto& parameter : component.parameters) {
            item["parameters"].push_back(json{
                {"name", parameter.name}, {"category", parameter.category}, {"unit", parameter.unit},
                {"min", parameter.min_value}, {"max", parameter.max_value},
                {"default", parameter.default_value}, {"current", parameter.current_value},
                {"description", parameter.description}
            });
        }
        spec["components"].push_back(std::move(item));
    }
    spec["capabilities"] = json::array();
    for (const auto capability : machine.specification.capabilities) {
        spec["capabilities"].push_back(CapabilityToString(capability));
    }
    spec["specifications"] = machine.specification.specifications;
    spec["tags"] = machine.specification.tags;
    return json{
        {"id", machine.id}, {"name", machine.name},
        {"machine_type", MachineTypeToString(machine.type)},
        {"confidence", nullptr}, {"specification", std::move(spec)},
        {"is_validated", false}
    };
}

void MachineLearningSystem::IngestMachineData(const std::string& dataPath) {
    const auto extension = Lower(std::filesystem::path(dataPath).extension().string());
    if (extension == ".stp" || extension == ".step" || extension == ".iges" || extension == ".igs") {
        IngestCADFile(dataPath);
        return;
    }
    if (extension != ".json") throw std::runtime_error("Unsupported machine data format: " + extension);
    std::ifstream file(dataPath);
    if (!file.is_open()) throw std::runtime_error("Cannot open machine specification: " + dataPath);
    json data;
    try {
        file >> data;
    } catch (const std::exception& error) {
        throw std::runtime_error("Invalid machine specification JSON: " + std::string(error.what()));
    }
    auto spec = ParseMachineSpecification(data, dataPath);
    m_KnownMachines.erase(std::remove_if(m_KnownMachines.begin(), m_KnownMachines.end(),
        [&](const MachineSpecification& machine) { return machine.id == spec.id; }), m_KnownMachines.end());
    AddMachineToDatabase(spec);
}

void MachineLearningSystem::IngestCADFile(const std::string&) { throw std::runtime_error(kCadUnavailable); }
void MachineLearningSystem::IngestSpecification(const std::string& path) { IngestMachineData(path); }
void MachineLearningSystem::IngestSimulationResult(const std::string&) { ThrowTrainingUnavailable(); }
void MachineLearningSystem::IngestFromDatabase(const std::string&) { ThrowTrainingUnavailable(); }
void MachineLearningSystem::IngestMachineDataset(const std::vector<std::string>& paths) {
    for (const auto& path : paths) IngestMachineData(path);
}

void MachineLearningSystem::LearnFromMachines() { ThrowTrainingUnavailable(); }
void MachineLearningSystem::LearnParameterRanges() { ThrowTrainingUnavailable(); }
void MachineLearningSystem::LearnStructuralPatterns() { ThrowTrainingUnavailable(); }
void MachineLearningSystem::LearnBehavioralPatterns() { ThrowTrainingUnavailable(); }
void MachineLearningSystem::LearnDesignConstraints() { ThrowTrainingUnavailable(); }
void MachineLearningSystem::LearnComponentRelationships() { ThrowTrainingUnavailable(); }

void MachineLearningSystem::CreateMachineFamily(MachineType, const std::string&) { ThrowTrainingUnavailable(); }
void MachineLearningSystem::AddToFamily(const std::string&, const std::string&) { ThrowTrainingUnavailable(); }
MachineFamily MachineLearningSystem::GetMachineFamily(const std::string&) { ThrowTrainingUnavailable(); }
std::vector<MachineFamily> MachineLearningSystem::GetAllFamilies() { return {}; }

GeneratedMachine MachineLearningSystem::GenerateMachine(
    MachineType, const std::map<std::string, float>&, const std::vector<std::string>&) {
    ThrowGenerationUnavailable();
}
GeneratedMachine MachineLearningSystem::GenerateVariant(
    const std::string&, const std::map<std::string, float>&) {
    ThrowGenerationUnavailable();
}
std::vector<GeneratedMachine> MachineLearningSystem::GenerateFamilyVariants(const std::string&, int) {
    ThrowGenerationUnavailable();
}
GeneratedCode MachineLearningSystem::GenerateMachineCode(const GeneratedMachine&) { ThrowGenerationUnavailable(); }
GeneratedCode MachineLearningSystem::GenerateComponentCode(
    MachineComponent, const std::vector<MachineParameter>&) {
    ThrowGenerationUnavailable();
}

bool MachineLearningSystem::CompileGeneratedCode(GeneratedCode& code) {
    code.compiles_successfully = false;
    code.error_log = kGenerationUnavailable;
    return false;
}

bool MachineLearningSystem::ValidateGeneratedMachine(GeneratedMachine& machine) {
    machine.is_validated = false;
    return false;
}

bool MachineLearningSystem::IntegrateMachineIntoApp(GeneratedMachine&) { ThrowGenerationUnavailable(); }

bool MachineLearningSystem::InstantiateMachineInECS(const GeneratedMachine& machine, json* outReport) {
    auto* scene = SZM::SimulationEngine::GetInstance().GetScene();
    if (!scene) {
        if (outReport) {
            *outReport = json{
                {"machine_id", machine.id}, {"machine_name", machine.name},
                {"machine_type", MachineTypeToString(machine.type)}, {"integrated", false},
                {"error", "No active Scene found for instantiation"}, {"components", json::array()}
            };
        }
        return false;
    }

    auto machineEntity = scene->CreateEntity(machine.name);
    scene->GetComponent<SZM::SceneGraph::TransformComponent>(machineEntity) =
        SZM::SceneGraph::TransformComponent{};
    SZM::SceneGraph::MeshComponent rootMesh;
    rootMesh.meshId = "primitive_cube";
    scene->AddComponent<SZM::SceneGraph::MeshComponent>(machineEntity, rootMesh);

    json componentsReport = json::array();
    size_t index = 0;
    for (const auto& component : machine.specification.components) {
        auto componentEntity = scene->CreateEntity(component.name);
        const auto position = ComponentPosition(component, index);
        SZM::SceneGraph::TransformComponent transform;
        transform.parentEntity = machineEntity;
        transform.position = {position[0], position[1], position[2]};
        scene->GetComponent<SZM::SceneGraph::TransformComponent>(componentEntity) = transform;

        SZM::SceneGraph::PhysicsStateComponent physics;
        json parametersReport = json::object();
        for (const auto& parameter : component.parameters) {
            parametersReport[parameter.name] = parameter.current_value;
            if (parameter.name == "power" || parameter.name == "max_torque" ||
                parameter.name == "max_speed" || parameter.name == "spindle_speed") {
                physics.appliedForce = parameter.current_value;
            }
        }
        scene->AddComponent<SZM::SceneGraph::PhysicsStateComponent>(componentEntity, physics);
        SZM::SceneGraph::MeshComponent mesh;
        mesh.meshId = ComponentMeshId(component.type);
        scene->AddComponent<SZM::SceneGraph::MeshComponent>(componentEntity, mesh);
        componentsReport.push_back(json{
            {"name", component.name}, {"type", MachineComponentToString(component.type)},
            {"entity", static_cast<uint64_t>(componentEntity)},
            {"position", {position[0], position[1], position[2]}},
            {"mesh_id", mesh.meshId}, {"parameters", parametersReport}
        });
        ++index;
    }

    if (outReport) {
        *outReport = json{
            {"machine_id", machine.id}, {"machine_name", machine.name},
            {"machine_type", MachineTypeToString(machine.type)}, {"integrated", true},
            {"parent_entity", static_cast<uint64_t>(machineEntity)},
            {"component_count", componentsReport.size()}, {"components", componentsReport},
            {"validation", "structural_dto_only"}
        };
    }
    return true;
}

bool MachineLearningSystem::IntegrateMachineJsonIntoApp(const json& specificationJson, json* outReport) {
    RejectRemoteAiClaims(specificationJson);
    const json& specJson = specificationJson.contains("specification")
        ? specificationJson["specification"] : specificationJson;
    GeneratedMachine machine{};
    machine.specification = ParseMachineSpecification(specJson);
    machine.id = machine.specification.id;
    machine.name = machine.specification.name;
    machine.type = machine.specification.type;
    machine.confidence_score = std::nullopt;
    machine.is_validated = false;
    // Structural ECS conversion is deterministic; do not record an AI-generated machine.
    return InstantiateMachineInECS(machine, outReport);
}

bool MachineLearningSystem::PushMachineToOmniverse(const GeneratedMachine&) { ThrowGenerationUnavailable(); }
bool MachineLearningSystem::RegisterMachineComponent(const std::string&, const GeneratedCode&) {
    ThrowGenerationUnavailable();
}
std::string MachineLearningSystem::GetMachineHeader() const { ThrowGenerationUnavailable(); }

void MachineLearningSystem::AddMachineToDatabase(const MachineSpecification& machine) {
    m_KnownMachines.push_back(machine);
}

std::vector<MachineSpecification> MachineLearningSystem::SearchMachines(
    MachineType type, const std::map<std::string, float>& constraints) {
    for (const auto& [name, value] : constraints) {
        if (!std::isfinite(value)) throw std::runtime_error("Search constraint must be finite: " + name);
    }
    std::vector<MachineSpecification> results;
    for (const auto& machine : m_KnownMachines) {
        if (machine.type != type && type != MachineType::GENERIC) continue;
        bool matches = true;
        for (const auto& [name, value] : constraints) {
            bool found = false;
            for (const auto& component : machine.components) {
                for (const auto& parameter : component.parameters) {
                    if (parameter.name == name) {
                        found = true;
                        if (parameter.current_value != value) matches = false;
                        break;
                    }
                }
                if (found) break;
            }
            if (!found) matches = false;
        }
        if (matches) results.push_back(machine);
    }
    return results;
}

MachineSpecification* MachineLearningSystem::FindMachineById(const std::string& id) {
    for (auto& machine : m_KnownMachines) if (machine.id == id) return &machine;
    return nullptr;
}

void MachineLearningSystem::UpdateMachineKnowledge(const std::string&, const json&) { ThrowTrainingUnavailable(); }
void MachineLearningSystem::ExportLearnedPatterns(const std::string&) { ThrowTrainingUnavailable(); }
void MachineLearningSystem::ImportLearnedPatterns(const std::string&) { ThrowTrainingUnavailable(); }
void MachineLearningSystem::ExportMachineFamily(const std::string&, const std::string&) { ThrowTrainingUnavailable(); }

std::vector<LearnedPattern> MachineLearningSystem::FindPatterns(
    const std::string&, const std::string&) {
    return {};
}

std::map<std::string, std::vector<float>> MachineLearningSystem::PredictParameters(
    MachineType, const std::map<std::string, float>&) {
    ThrowTrainingUnavailable();
}

std::vector<std::string> MachineLearningSystem::SuggestImprovements(const std::string&) {
    ThrowTrainingUnavailable();
}

json MachineLearningSystem::GetStatistics() {
    json componentBreakdown = json::object();
    for (const auto& machine : m_KnownMachines) {
        componentBreakdown[std::to_string(static_cast<int>(machine.type))] = machine.components.size();
    }
    return json{
        {"status", "ingestion_only"},
        {"error", kTrainingUnavailable},
        {"total_machines_ingested", m_KnownMachines.size()},
        {"total_patterns_learned", 0},
        {"total_families", 0},
        {"total_generated", 0},
        {"average_confidence", nullptr},
        {"component_breakdown", componentBreakdown}
    };
}

int MachineLearningSystem::GetTotalMachinesLearned() { return 0; }
int MachineLearningSystem::GetTotalPatternsLearned() { return 0; }
int MachineLearningSystem::GetTotalFamiliesCreated() { return 0; }
int MachineLearningSystem::GetTotalGeneratedMachines() { return 0; }

} // namespace SZM::AI::Machines
