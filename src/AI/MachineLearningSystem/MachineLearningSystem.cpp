#include "MachineLearningSystem.hpp"
#include <fstream>
#include <sstream>
#include <algorithm>
#include <random>
#include <set>
#include <array>
#include <cctype>
#include <filesystem>
#include <iostream>
#include <cstdlib>
#include <system_error>

#include "Simulation/SimulationEngine.hpp"
#include "Scene/Scene.hpp"
#include "Scene/Components.hpp"
#include "Omniverse/OmniverseConnector.hpp"

namespace SZM::AI::Machines {

namespace {

// --- Plan 5 helpers: string<->enum mapping and safe JSON access ---

MachineType MachineTypeFromString(const std::string& raw) {
    std::string t = raw;
    for (char& c : t) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    if (t == "cnc_mill" || t == "cncmill" || t == "mill" || t == "milling_machine") return MachineType::CNC_MILL;
    if (t == "cnc_lathe" || t == "lathe") return MachineType::CNC_LATHE;
    if (t == "robot_arm" || t == "robotarm" || t == "robotic_arm") return MachineType::ROBOT_ARM;
    if (t == "printer_3d" || t == "3d_printer" || t == "printer") return MachineType::PRINTER_3D;
    if (t == "laser_cutter") return MachineType::LASER_CUTTER;
    if (t == "plasma_cutter") return MachineType::PLASMA_CUTTER;
    if (t == "conveyor") return MachineType::CONVEYOR;
    if (t == "press") return MachineType::PRESS;
    if (t == "injector") return MachineType::INJECTOR;
    return MachineType::CUSTOM;
}

std::string MachineTypeToString(MachineType type) {
    switch (type) {
        case MachineType::CNC_MILL: return "cnc_mill";
        case MachineType::CNC_LATHE: return "cnc_lathe";
        case MachineType::PRINTER_3D: return "printer_3d";
        case MachineType::LASER_CUTTER: return "laser_cutter";
        case MachineType::PLASMA_CUTTER: return "plasma_cutter";
        case MachineType::ROBOT_ARM: return "robot_arm";
        case MachineType::CONVEYOR: return "conveyor";
        case MachineType::PRESS: return "press";
        case MachineType::INJECTOR: return "injector";
        default: return "generic";
    }
}

MachineComponent MachineComponentFromString(const std::string& raw) {
    std::string t = raw;
    for (char& c : t) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    if (t == "frame" || t == "base" || t == "bed") return MachineComponent::FRAME;
    if (t == "spindle" || t == "headstock") return MachineComponent::SPINDLE;
    if (t == "linear_motion" || t == "linear" || t == "table" || t == "axis" || t == "gantry") return MachineComponent::LINEARMOTION;
    if (t == "motor" || t == "joint" || t == "actuator") return MachineComponent::MOTOR;
    if (t == "gearbox") return MachineComponent::GEARBOX;
    if (t == "pump") return MachineComponent::PUMP;
    if (t == "valve") return MachineComponent::VALVE;
    if (t == "sensor") return MachineComponent::SENSOR;
    if (t == "controller") return MachineComponent::CONTROLLER;
    if (t == "cooling") return MachineComponent::COOLING;
    if (t == "electrical") return MachineComponent::ELECTRICAL;
    return MachineComponent::CUSTOM;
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
        default: return "custom";
    }
}

std::string JsonValueToString(const json& value) {
    if (value.is_string()) return value.get<std::string>();
    return value.dump();
}

float JsonFloat(const json& obj, const char* key, float fallback) {
    if (!obj.is_object() || !obj.contains(key)) return fallback;
    const auto& v = obj[key];
    if (v.is_number()) return v.get<float>();
    if (v.is_string()) {
        try { return std::stof(v.get<std::string>()); } catch (...) { return fallback; }
    }
    return fallback;
}

// Deterministic child placement inside the machine parent entity.
std::array<float, 3> ComponentPosition(const MachineComponentSpec& comp, size_t index) {
    const float i = static_cast<float>(index);
    switch (comp.type) {
        case MachineComponent::FRAME: return {0.0f, 0.0f, 0.0f};
        case MachineComponent::SPINDLE: return {0.0f, 0.0f, 1.1f};
        case MachineComponent::LINEARMOTION: return {0.4f * i, 0.0f, 0.45f};
        case MachineComponent::MOTOR: return {0.0f, 0.0f, 0.3f + 0.25f * i};
        default: return {0.3f * i, 0.0f, 0.2f * i};
    }
}

std::string ComponentMeshId(MachineComponent type) {
    switch (type) {
        case MachineComponent::SPINDLE:
        case MachineComponent::MOTOR:
            return "primitive_cylinder";
        default:
            return "primitive_cube";
    }
}

} // namespace

MachineLearningSystem& MachineLearningSystem::GetInstance() {
    static MachineLearningSystem instance;
    return instance;
}

std::string MachineLearningSystem::ResolveMachineDataDirectory() {
    namespace fs = std::filesystem;
    std::vector<fs::path> candidates;
    if (const char* overridePath = std::getenv("SZM_MACHINE_DATA_DIR"); overridePath && *overridePath) {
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
        // Developer build: build-final/SZM_Forge is one directory below repo root.
        candidates.push_back(executableDirectory.parent_path() / "machine_data");
        // AppImage: AppDir/usr/bin/SZM_Forge with assets in usr/share/szm_forge.
        candidates.push_back(executableDirectory.parent_path() / "share" / "szm_forge" / "machine_data");
    }

    std::error_code cwdError;
    const auto cwd = fs::current_path(cwdError);
    if (!cwdError) candidates.push_back(cwd / "machine_data");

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
    if (m_IsInitialized) return;
    
    std::cout << "[MachineLearningSystem] Initializing..." << std::endl;
    
    // Initialize code templates for each component type
    InitializeCodeTemplates();

    // Load the shipped, illustrative machine examples independently of the
    // process working directory (source checkout, tar install or AppImage).
    const std::string dataDir = ResolveMachineDataDirectory();
    if (dataDir.empty()) {
        std::cout << "[MachineLearningSystem] No machine_data runtime directory found; sample learning is unavailable."
                  << std::endl;
    } else {
        std::vector<std::string> datasets;
        std::error_code ec;
        for (const auto& entry : std::filesystem::directory_iterator(dataDir, ec)) {
            if (ec) break;
            if (entry.is_regular_file(ec) && entry.path().extension() == ".json") {
                datasets.push_back(entry.path().string());
            }
        }
        std::sort(datasets.begin(), datasets.end());
        if (!datasets.empty()) {
            IngestMachineDataset(datasets);
            LearnFromMachines();
        } else {
            std::cout << "[MachineLearningSystem] No runtime machine JSON examples found in " << dataDir << std::endl;
        }
    }

    m_IsInitialized = true;
    std::cout << "[MachineLearningSystem] Initialized successfully" << std::endl;
}

void MachineLearningSystem::Shutdown() {
    if (!m_IsInitialized) return;
    
    // Keep generated output in per-user data, never in an installed release or
    // the caller's arbitrary working directory.
    const std::string outputPath = ResolveLearnedPatternsPath();
    if (!outputPath.empty()) {
        ExportLearnedPatterns(outputPath);
    } else {
        std::cerr << "[MachineLearningSystem] No writable per-user data directory; learned patterns were not exported."
                  << std::endl;
    }
    
    m_IsInitialized = false;
    std::cout << "[MachineLearningSystem] Shutdown complete" << std::endl;
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// DATA INGESTION
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━


MachineSpecification MachineLearningSystem::ParseMachineSpecification(const json& spec_data,
                                                                     const std::string& source_file) {
    MachineSpecification spec;
    spec.id = spec_data.value("id", std::string(""));
    spec.name = spec_data.value("name", "Unknown Machine");
    spec.manufacturer = spec_data.value("manufacturer", "Unknown");
    spec.model = spec_data.value("model", "");
    spec.source_file = source_file;

    // Type may arrive as "machine_type" (Python) or "type" (sample datasets)
    std::string typeStr = spec_data.value("machine_type", spec_data.value("type", std::string("")));
    spec.type = MachineTypeFromString(typeStr);

    if (spec_data.contains("components") && spec_data["components"].is_array()) {
        for (const auto& comp : spec_data["components"]) {
            MachineComponentSpec comp_spec;
            comp_spec.id = comp.value("id", std::string(""));
            comp_spec.name = comp.value("name", "Component");
            comp_spec.type = MachineComponentFromString(comp.value("type", std::string("")));

            if (comp.contains("parameters") && comp["parameters"].is_array()) {
                for (const auto& param : comp["parameters"]) {
                    MachineParameter prm;
                    prm.name = param.value("name", "param");
                    prm.category = param.value("category", "general");
                    prm.unit = param.value("unit", "");
                    prm.min_value = JsonFloat(param, "min", 0.0f);
                    prm.max_value = JsonFloat(param, "max", 100.0f);
                    prm.default_value = JsonFloat(param, "default", 50.0f);
                    prm.current_value = param.contains("current") ? JsonFloat(param, "current", prm.default_value)
                                                                  : prm.default_value;
                    prm.description = param.value("description", "");
                    comp_spec.parameters.push_back(prm);
                }
            }
            spec.components.push_back(comp_spec);
        }
    }

    if (spec_data.contains("capabilities") && spec_data["capabilities"].is_array()) {
        for (const auto& cap : spec_data["capabilities"]) {
            std::string c = cap.is_string() ? cap.get<std::string>() : cap.dump();
            if (c == "kinematics") spec.capabilities.push_back(SimulationCapability::KINEMATICS);
            else if (c == "dynamics") spec.capabilities.push_back(SimulationCapability::DYNAMICS);
            else if (c == "thermal") spec.capabilities.push_back(SimulationCapability::THERMAL);
            else if (c == "structural") spec.capabilities.push_back(SimulationCapability::STRUCTURAL);
            else if (c == "fluids") spec.capabilities.push_back(SimulationCapability::FLUIDS);
            else if (c == "electrical") spec.capabilities.push_back(SimulationCapability::ELECTRICAL);
            else if (c == "control_system" || c == "control") spec.capabilities.push_back(SimulationCapability::CONTROL_SYSTEM);
        }
    }

    // Specifications may hold numbers (generated machines echo parameters) - never throw
    if (spec_data.contains("specifications") && spec_data["specifications"].is_object()) {
        for (const auto& [key, value] : spec_data["specifications"].items()) {
            spec.specifications[key] = JsonValueToString(value);
        }
    }

    if (spec_data.contains("tags") && spec_data["tags"].is_array()) {
        for (const auto& tag : spec_data["tags"]) {
            if (tag.is_string()) spec.tags.push_back(tag.get<std::string>());
        }
    }

    if (spec.id.empty()) spec.id = GenerateUniqueId();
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
    for (const auto& comp : machine.specification.components) {
        json c;
        c["id"] = comp.id;
        c["name"] = comp.name;
        c["type"] = MachineComponentToString(comp.type);
        c["parameters"] = json::array();
        for (const auto& prm : comp.parameters) {
            c["parameters"].push_back({
                {"name", prm.name}, {"category", prm.category}, {"unit", prm.unit},
                {"min", prm.min_value}, {"max", prm.max_value},
                {"default", prm.default_value}, {"current", prm.current_value},
                {"description", prm.description},
            });
        }
        spec["components"].push_back(c);
    }
    spec["capabilities"] = json::array();
    for (auto cap : machine.specification.capabilities) {
        switch (cap) {
            case SimulationCapability::KINEMATICS: spec["capabilities"].push_back("kinematics"); break;
            case SimulationCapability::DYNAMICS: spec["capabilities"].push_back("dynamics"); break;
            case SimulationCapability::THERMAL: spec["capabilities"].push_back("thermal"); break;
            case SimulationCapability::STRUCTURAL: spec["capabilities"].push_back("structural"); break;
            case SimulationCapability::FLUIDS: spec["capabilities"].push_back("fluids"); break;
            case SimulationCapability::ELECTRICAL: spec["capabilities"].push_back("electrical"); break;
            case SimulationCapability::CONTROL_SYSTEM: spec["capabilities"].push_back("control_system"); break;
        }
    }
    spec["specifications"] = json::object();
    for (const auto& [key, value] : machine.specification.specifications) {
        spec["specifications"][key] = value;
    }
    spec["tags"] = machine.specification.tags;

    return {
        {"id", machine.id},
        {"name", machine.name},
        {"machine_type", MachineTypeToString(machine.type)},
        {"confidence", machine.confidence_score},
        {"specification", spec},
    };
}

void MachineLearningSystem::IngestMachineData(const std::string& data_path) {
    std::cout << "[MachineLearningSystem] Ingesting machine data from: " << data_path << std::endl;
    
    // Check file extension
    std::string extension = data_path.substr(data_path.find_last_of('.') + 1);
    
    if (extension == "json") {
        // JSON specification file
        std::ifstream file(data_path);
        if (file.is_open()) {
            json spec_data;
            file >> spec_data;

            MachineSpecification spec = ParseMachineSpecification(spec_data, data_path);

            // Dedupe by id: re-ingesting the same dataset replaces the old entry
            // (AddMachineToDatabase appends, so remove any previous copy first).
            if (!spec.id.empty()) {
                m_KnownMachines.erase(
                    std::remove_if(m_KnownMachines.begin(), m_KnownMachines.end(),
                                   [&spec](const MachineSpecification& m) { return m.id == spec.id; }),
                    m_KnownMachines.end());
            }
            AddMachineToDatabase(spec);

            std::cout << "[MachineLearningSystem] Ingested machine: " << spec.name << std::endl;
        }
    }
    else if (extension == "stp" || extension == "step" || extension == "iges" || extension == "igs") {
        // CAD file - extract geometry information
        IngestCADFile(data_path);
    }
    else {
        std::cerr << "[MachineLearningSystem] Unsupported file format: " << extension << std::endl;
    }
}

void MachineLearningSystem::IngestCADFile(const std::string& cad_file_path) {
    std::cout << "[MachineLearningSystem] Processing CAD file: " << cad_file_path << std::endl;
    
    // In a real implementation, this would use CAD kernels (Mayo, OpenCASCADE)
    // to extract geometry information
    
    MachineSpecification spec;
    spec.id = GenerateUniqueId();
    spec.name = "Imported CAD: " + cad_file_path;
    spec.type = MachineType::GENERIC;
    spec.source_file = cad_file_path;
    
    // Placeholder - would extract actual geometry
    MachineGeometry geom;
    geom.geometry_id = spec.id;
    geom.bounding_box = {0, 0, 0, 100, 100, 50}; // Placeholder dimensions
    geom.mesh_file = cad_file_path;
    
    std::cout << "[MachineLearningSystem] CAD file processed (placeholder implementation)" << std::endl;
}

void MachineLearningSystem::IngestSpecification(const std::string& spec_json_path) {
    IngestMachineData(spec_json_path);
}

void MachineLearningSystem::IngestSimulationResult(const std::string& result_path) {
    std::cout << "[MachineLearningSystem] Ingesting simulation result: " << result_path << std::endl;
    // Would parse simulation results and learn from them
}

void MachineLearningSystem::IngestFromDatabase(const std::string& db_connection) {
    std::cout << "[MachineLearningSystem] Ingesting from database: " << db_connection << std::endl;
    // Would connect to database and import machine data
}

void MachineLearningSystem::IngestMachineDataset(const std::vector<std::string>& data_paths) {
    std::cout << "[MachineLearningSystem] Ingesting dataset with " << data_paths.size() << " files..." << std::endl;
    
    for (const auto& path : data_paths) {
        IngestMachineData(path);
    }
    
    std::cout << "[MachineLearningSystem] Dataset ingestion complete. Total machines: " 
              << m_KnownMachines.size() << std::endl;
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// PATTERN LEARNING
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

void MachineLearningSystem::LearnFromMachines() {
    std::cout << "[MachineLearningSystem] Learning from " << m_KnownMachines.size() << " machines..." << std::endl;
    
    LearnParameterRanges();
    LearnStructuralPatterns();
    LearnBehavioralPatterns();
    LearnDesignConstraints();
    LearnComponentRelationships();
    
    std::cout << "[MachineLearningSystem] Learning complete. Patterns found: " 
              << m_LearnedPatterns.size() << std::endl;
}

void MachineLearningSystem::LearnParameterRanges() {
    std::cout << "[MachineLearningSystem] Learning parameter ranges..." << std::endl;
    
    std::map<std::string, std::pair<float, float>> param_ranges;
    std::map<std::string, std::vector<float>> param_values;
    
    // Collect all parameter values across machines
    for (const auto& machine : m_KnownMachines) {
        for (const auto& comp : machine.components) {
            for (const auto& param : comp.parameters) {
                param_values[param.name].push_back(param.current_value);
                param_ranges[param.name].first = std::min(param_ranges[param.name].first, param.min_value);
                param_ranges[param.name].second = std::max(param_ranges[param.name].second, param.max_value);
            }
        }
    }
    
    // Create patterns for common parameters
    for (const auto& [name, values] : param_values) {
        if (values.size() >= MIN_PATTERN_OCCURRENCES) {
            LearnedPattern pattern;
            pattern.id = GenerateUniqueId();
            pattern.pattern_type = "parameter_range";
            pattern.description = "Parameter '" + name + "' ranges from " + 
                                 std::to_string(param_ranges[name].first) + " to " +
                                 std::to_string(param_ranges[name].second);
            
            pattern.pattern_data["min"] = param_ranges[name].first;
            pattern.pattern_data["max"] = param_ranges[name].second;
            
            // Calculate statistics
            float sum = 0;
            for (float v : values) sum += v;
            float mean = sum / values.size();
            pattern.pattern_data["mean"] = mean;
            pattern.confidence = std::min(1.0f, values.size() / 10.0f);
            pattern.occurrence_count = values.size();
            
            m_LearnedPatterns.push_back(pattern);
        }
    }
}

void MachineLearningSystem::LearnStructuralPatterns() {
    std::cout << "[MachineLearningSystem] Learning structural patterns..." << std::endl;
    
    // Analyze common component combinations
    std::map<std::string, int> component_combinations;
    
    for (const auto& machine : m_KnownMachines) {
        std::vector<std::string> comp_types;
        for (const auto& comp : machine.components) {
            comp_types.push_back(comp.name);
        }
        std::sort(comp_types.begin(), comp_types.end());
        
        std::string key;
        for (const auto& ct : comp_types) {
            key += ct + "+";
        }
        component_combinations[key]++;
    }
    
    // Create patterns for common structures
    for (const auto& [structure, count] : component_combinations) {
        if (count >= MIN_PATTERN_OCCURRENCES) {
            LearnedPattern pattern;
            pattern.id = GenerateUniqueId();
            pattern.pattern_type = "structure";
            pattern.description = "Common component combination: " + structure;
            pattern.pattern_data["components"] = structure;
            pattern.pattern_data["frequency"] = count;
            pattern.confidence = std::min(1.0f, count / 10.0f);
            pattern.occurrence_count = count;
            
            m_LearnedPatterns.push_back(pattern);
        }
    }
}

void MachineLearningSystem::LearnBehavioralPatterns() {
    std::cout << "[MachineLearningSystem] Learning behavioral patterns..." << std::endl;
    
    // Learn common behaviors and their parameter dependencies
    for (const auto& machine : m_KnownMachines) {
        LearnedPattern pattern;
        pattern.id = GenerateUniqueId();
        pattern.pattern_type = "behavior";
        pattern.description = "Machine '" + machine.name + "' behavior model";
        
        for (const auto& comp : machine.components) {
            for (const auto& param : comp.parameters) {
                if (param.category == "performance" || param.category == "control") {
                    pattern.pattern_data[param.name] = param.current_value;
                }
            }
        }
        
        pattern.occurrence_count = 1;
        pattern.confidence = 0.5f;
        
        m_LearnedPatterns.push_back(pattern);
    }
}

void MachineLearningSystem::LearnDesignConstraints() {
    std::cout << "[MachineLearningSystem] Learning design constraints..." << std::endl;
    
    // Learn constraints between parameters
    for (const auto& machine : m_KnownMachines) {
        for (const auto& comp : machine.components) {
            // Check for parameter dependencies
            for (size_t i = 0; i < comp.parameters.size(); i++) {
                for (size_t j = i + 1; j < comp.parameters.size(); j++) {
                    const auto& p1 = comp.parameters[i];
                    const auto& p2 = comp.parameters[j];
                    
                    // If both exist, there's likely a constraint
                    LearnedPattern constraint;
                    constraint.id = GenerateUniqueId();
                    constraint.pattern_type = "constraint";
                    constraint.description = comp.name + ": " + p1.name + " relates to " + p2.name;
                    constraint.pattern_data["component"] = comp.name;
                    constraint.pattern_data["param1"] = p1.name;
                    constraint.pattern_data["param2"] = p2.name;
                    constraint.pattern_data["p1_range"] = {p1.min_value, p1.max_value};
                    constraint.pattern_data["p2_range"] = {p2.min_value, p2.max_value};
                    constraint.confidence = 0.6f;
                    constraint.occurrence_count = 1;
                    
                    m_LearnedPatterns.push_back(constraint);
                }
            }
        }
    }
}

void MachineLearningSystem::LearnComponentRelationships() {
    std::cout << "[MachineLearningSystem] Learning component relationships..." << std::endl;
    
    // Build component compatibility graph
    std::map<std::string, std::set<std::string>> compatibility;
    
    for (const auto& machine : m_KnownMachines) {
        for (const auto& comp : machine.components) {
            for (const auto& other : machine.components) {
                if (comp.id != other.id) {
                    compatibility[comp.name].insert(other.name);
                }
            }
        }
    }
    
    // Create patterns for compatible components
    for (const auto& [comp, compatibles] : compatibility) {
        if (compatibles.size() >= 2) {
            LearnedPattern pattern;
            pattern.id = GenerateUniqueId();
            pattern.pattern_type = "component_relationship";
            pattern.description = comp + " is commonly paired with " + 
                                 std::to_string(compatibles.size()) + " other components";
            
            std::vector<std::string> comp_list(compatibles.begin(), compatibles.end());
            pattern.pattern_data["compatible_components"] = comp_list;
            pattern.pattern_data["primary_component"] = comp;
            pattern.confidence = 0.7f;
            pattern.occurrence_count = 1;
            
            m_LearnedPatterns.push_back(pattern);
        }
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// MACHINE FAMILIES
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

void MachineLearningSystem::CreateMachineFamily(MachineType type, const std::string& family_name) {
    MachineFamily family;
    family.id = GenerateUniqueId();
    family.name = family_name;
    family.base_type = type;
    
    // Find machines of this type
    for (const auto& machine : m_KnownMachines) {
        if (machine.type == type) {
            family.variant_ids.push_back(machine.id);
            
            // Extract common parameters
            for (const auto& comp : machine.components) {
                for (const auto& param : comp.parameters) {
                    family.common_parameters[param.name].push_back(param.current_value);
                }
            }
        }
    }
    
    m_MachineFamilies[family.id] = family;
    
    std::cout << "[MachineLearningSystem] Created family '" << family_name << "' with " 
              << family.variant_ids.size() << " machines" << std::endl;
}

void MachineLearningSystem::AddToFamily(const std::string& family_id, const std::string& machine_id) {
    auto it = m_MachineFamilies.find(family_id);
    if (it != m_MachineFamilies.end()) {
        it->second.variant_ids.push_back(machine_id);
    }
}

MachineFamily MachineLearningSystem::GetMachineFamily(const std::string& family_id) {
    if (m_MachineFamilies.find(family_id) != m_MachineFamilies.end()) {
        return m_MachineFamilies[family_id];
    }
    return MachineFamily{};
}

std::vector<MachineFamily> MachineLearningSystem::GetAllFamilies() {
    std::vector<MachineFamily> families;
    for (const auto& [id, family] : m_MachineFamilies) {
        families.push_back(family);
    }
    return families;
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// MACHINE GENERATION
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

GeneratedMachine MachineLearningSystem::GenerateMachine(
    MachineType type,
    const std::map<std::string, float>& parameters,
    const std::vector<std::string>& required_capabilities
) {
    std::cout << "[MachineLearningSystem] Generating machine of type " << (int)type << std::endl;
    
    GeneratedMachine machine;
    machine.id = GenerateUniqueId();
    machine.type = type;
    
    // Set name based on type
    switch (type) {
        case MachineType::CNC_MILL: machine.name = "Generated CNC Mill"; break;
        case MachineType::CNC_LATHE: machine.name = "Generated CNC Lathe"; break;
        case MachineType::ROBOT_ARM: machine.name = "Generated Robot Arm"; break;
        case MachineType::PRINTER_3D: machine.name = "Generated 3D Printer"; break;
        default: machine.name = "Generated Machine";
    }
    
    // Generate specification from learned patterns
    machine.specification.id = machine.id;
    machine.specification.name = machine.name;
    machine.specification.type = type;
    
    // Create components based on patterns
    for (const auto& pattern : m_LearnedPatterns) {
        if (pattern.pattern_type == "structure" && pattern.confidence > MIN_PATTERN_CONFIDENCE) {
            // Add components based on common structure
            MachineComponentSpec comp;
            comp.id = GenerateUniqueId();
            comp.name = "Generated Component";
            comp.type = MachineComponent::CUSTOM;
            
            // Add parameters from patterns
            for (const auto& [param_name, value] : parameters) {
                MachineParameter p;
                p.name = param_name;
                p.current_value = value;
                p.min_value = value * 0.5f;
                p.max_value = value * 1.5f;
                p.default_value = value;
                comp.parameters.push_back(p);
            }
            
            machine.specification.components.push_back(comp);
        }
    }
    
    // Plan 5 fallback: no learned structure pattern -> default layout for the
    // type so a generated machine always has real components (never empty).
    if (machine.specification.components.empty()) {
        struct DefaultComp { const char* name; MachineComponent type; };
        std::vector<DefaultComp> defaults;
        switch (type) {
            case MachineType::CNC_MILL:
                defaults = {{"Machine Frame", MachineComponent::FRAME},
                            {"Work Table", MachineComponent::LINEARMOTION},
                            {"Main Spindle", MachineComponent::SPINDLE},
                            {"X Axis", MachineComponent::LINEARMOTION},
                            {"Y Axis", MachineComponent::LINEARMOTION},
                            {"Z Axis", MachineComponent::LINEARMOTION}};
                break;
            case MachineType::CNC_LATHE:
                defaults = {{"Machine Bed", MachineComponent::FRAME},
                            {"Headstock", MachineComponent::SPINDLE},
                            {"Carriage", MachineComponent::LINEARMOTION},
                            {"Tailstock", MachineComponent::LINEARMOTION}};
                break;
            case MachineType::ROBOT_ARM:
                defaults = {{"Base", MachineComponent::FRAME},
                            {"Shoulder Joint", MachineComponent::MOTOR},
                            {"Elbow Joint", MachineComponent::MOTOR},
                            {"Wrist Joint", MachineComponent::MOTOR},
                            {"Gripper", MachineComponent::CUSTOM}};
                break;
            case MachineType::PRINTER_3D:
                defaults = {{"Frame", MachineComponent::FRAME},
                            {"Gantry", MachineComponent::LINEARMOTION},
                            {"Print Head", MachineComponent::CUSTOM},
                            {"Build Plate", MachineComponent::LINEARMOTION}};
                break;
            default:
                defaults = {{"Machine Frame", MachineComponent::FRAME},
                            {"Main Assembly", MachineComponent::CUSTOM}};
                break;
        }
        for (const auto& def : defaults) {
            MachineComponentSpec comp;
            comp.id = GenerateUniqueId();
            comp.name = def.name;
            comp.type = def.type;
            for (const auto& [param_name, value] : parameters) {
                MachineParameter prm;
                prm.name = param_name;
                prm.current_value = value;
                prm.min_value = value * 0.5f;
                prm.max_value = value * 1.5f;
                prm.default_value = value;
                comp.parameters.push_back(prm);
            }
            machine.specification.components.push_back(comp);
        }
    }

    // Add required capabilities
    for (const auto& cap : required_capabilities) {
        if (cap == "kinematics") machine.specification.capabilities.push_back(SimulationCapability::KINEMATICS);
        else if (cap == "dynamics") machine.specification.capabilities.push_back(SimulationCapability::DYNAMICS);
        else if (cap == "thermal") machine.specification.capabilities.push_back(SimulationCapability::THERMAL);
        else if (cap == "structural") machine.specification.capabilities.push_back(SimulationCapability::STRUCTURAL);
    }
    
    // Generate behaviors
    MachineBehavior behavior;
    behavior.behavior_id = GenerateUniqueId();
    behavior.name = "Generated Behavior";
    behavior.description = "Behavior generated from learned patterns";
    behavior.physics_model = "GENERATED";
    machine.behaviors.push_back(behavior);
    
    // Calculate confidence based on learned patterns
    machine.confidence_score = 0.5f;
    for (const auto& pattern : m_LearnedPatterns) {
        if (pattern.pattern_type == "structure" || pattern.pattern_type == "parameter_range") {
            machine.confidence_score += pattern.confidence * 0.1f;
        }
    }
    machine.confidence_score = std::min(1.0f, machine.confidence_score);
    
    machine.is_compiled = false;
    machine.is_validated = false;
    
    m_GeneratedMachines.push_back(machine);
    
    std::cout << "[MachineLearningSystem] Generated machine: " << machine.name 
              << " (confidence: " << (machine.confidence_score * 100) << "%)" << std::endl;
    
    return machine;
}

GeneratedMachine MachineLearningSystem::GenerateVariant(
    const std::string& base_machine_id,
    const std::map<std::string, float>& modifications
) {
    auto* base = FindMachineById(base_machine_id);
    if (!base) {
        std::cerr << "[MachineLearningSystem] Base machine not found: " << base_machine_id << std::endl;
        return GeneratedMachine{};
    }
    
    std::map<std::string, float> params;
    for (const auto& comp : base->components) {
        for (const auto& param : comp.parameters) {
            params[param.name] = param.current_value;
        }
    }
    
    // Apply modifications
    for (const auto& [key, value] : modifications) {
        params[key] = value;
    }
    
    return GenerateMachine(base->type, params, {});
}

std::vector<GeneratedMachine> MachineLearningSystem::GenerateFamilyVariants(
    const std::string& family_id,
    int count
) {
    std::vector<GeneratedMachine> variants;
    auto family = GetMachineFamily(family_id);
    
    if (family.variant_ids.empty()) {
        std::cerr << "[MachineLearningSystem] Family has no variants to base on" << std::endl;
        return variants;
    }
    
    // Get parameter ranges from family
    std::map<std::string, std::pair<float, float>> ranges;
    for (const auto& [param, values] : family.common_parameters) {
        if (values.size() >= 2) {
            ranges[param] = {*std::min_element(values.begin(), values.end()),
                           *std::max_element(values.begin(), values.end())};
        }
    }
    
    // Generate variants with random parameters within ranges
    std::random_device rd;
    std::mt19937 gen(rd());
    
    for (int i = 0; i < count; i++) {
        std::map<std::string, float> params;
        for (const auto& [param, range] : ranges) {
            std::uniform_real_distribution<> dis(range.first, range.second);
            params[param] = dis(gen);
        }
        
        variants.push_back(GenerateMachine(family.base_type, params, {}));
    }
    
    return variants;
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// CODE GENERATION
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

void MachineLearningSystem::InitializeCodeTemplates() {
    // Initialize templates for common machine components
    
    // Motor template
    CodeTemplate motor_template;
    motor_template.template_id = "motor_template";
    motor_template.name = "Electric Motor";
    motor_template.component_type = MachineComponent::MOTOR;
    motor_template.header_template = R"(
#pragma once
#include <Simulation/SimulationComponent.hpp>

namespace SZM::Machines {

class GeneratedMotor : public SimulationComponent {
public:
    GeneratedMotor(const std::string& name);
    virtual ~GeneratedMotor() = default;
    
    void SetPower(float power);
    void SetRPM(float rpm);
    void SetTorque(float torque);
    
    float GetPower() const { return m_Power; }
    float GetRPM() const { return m_RPM; }
    float GetTorque() const { return m_Torque; }
    
    void Update(float delta_time) override;
    void Initialize() override;
    
private:
    float m_Power = 0.0f;
    float m_RPM = 0.0f;
    float m_Torque = 0.0f;
};

} // namespace SZM::Machines
)";
    
    motor_template.source_template = R"(
#include "GeneratedMotor.hpp"

namespace SZM::Machines {

GeneratedMotor::GeneratedMotor(const std::string& name) 
    : SimulationComponent(name) {
}

void GeneratedMotor::Initialize() {
    // Initialize motor physics
}

void GeneratedMotor::SetPower(float power) {
    m_Power = power;
    m_Torque = m_Power * 9550.0f / std::max(m_RPM, 1.0f);
}

void GeneratedMotor::SetRPM(float rpm) {
    m_RPM = rpm;
    m_Torque = m_Power * 9550.0f / std::max(m_RPM, 1.0f);
}

void GeneratedMotor::SetTorque(float torque) {
    m_Torque = torque;
    m_Power = m_Torque * m_RPM * 0.001396f;
}

void GeneratedMotor::Update(float delta_time) {
    // Update motor simulation
}

} // namespace SZM::Machines
)";
    
    m_ComponentTemplates[MachineComponent::MOTOR] = motor_template;
    
    // Spindle template
    CodeTemplate spindle_template;
    spindle_template.template_id = "spindle_template";
    spindle_template.name = "Machine Spindle";
    spindle_template.component_type = MachineComponent::SPINDLE;
    spindle_template.header_template = R"(
#pragma once
#include <Simulation/SimulationComponent.hpp>

namespace SZM::Machines {

class GeneratedSpindle : public SimulationComponent {
public:
    GeneratedSpindle(const std::string& name);
    virtual ~GeneratedSpindle() = default;
    
    void SetSpeed(float rpm);
    void SetCuttingForce(float force);
    
    float GetSpeed() const { return m_Speed; }
    float GetCuttingForce() const { return m_CuttingForce; }
    
    void Update(float delta_time) override;
    void Initialize() override;
    
private:
    float m_Speed = 0.0f;
    float m_CuttingForce = 0.0f;
};

} // namespace SZM::Machines
)";
    
    spindle_template.source_template = R"(
#include "GeneratedSpindle.hpp"

namespace SZM::Machines {

GeneratedSpindle::GeneratedSpindle(const std::string& name)
    : SimulationComponent(name) {
}

void GeneratedSpindle::Initialize() {
    // Initialize spindle
}

void GeneratedSpindle::SetSpeed(float rpm) {
    m_Speed = rpm;
}

void GeneratedSpindle::SetCuttingForce(float force) {
    m_CuttingForce = force;
}

void GeneratedSpindle::Update(float delta_time) {
    // Update spindle simulation
}

} // namespace SZM::Machines
)";
    
    m_ComponentTemplates[MachineComponent::SPINDLE] = spindle_template;
    
    // Linear motion template
    CodeTemplate linear_template;
    linear_template.template_id = "linear_motion_template";
    linear_template.name = "Linear Motion System";
    linear_template.component_type = MachineComponent::LINEARMOTION;
    linear_template.header_template = R"(
#pragma once
#include <Simulation/SimulationComponent.hpp>

namespace SZM::Machines {

class GeneratedLinearMotion : public SimulationComponent {
public:
    GeneratedLinearMotion(const std::string& name);
    virtual ~GeneratedLinearMotion() = default;
    
    void SetPosition(float pos);
    void SetVelocity(float vel);
    void SetAcceleration(float acc);
    
    float GetPosition() const { return m_Position; }
    float GetVelocity() const { return m_Velocity; }
    
    void Update(float delta_time) override;
    void Initialize() override;
    
private:
    float m_Position = 0.0f;
    float m_Velocity = 0.0f;
    float m_Acceleration = 0.0f;
};

} // namespace SZM::Machines
)";
    
    linear_template.source_template = R"(
#include "GeneratedLinearMotion.hpp"

namespace SZM::Machines {

GeneratedLinearMotion::GeneratedLinearMotion(const std::string& name)
    : SimulationComponent(name) {
}

void GeneratedLinearMotion::Initialize() {
    // Initialize linear motion system
}

void GeneratedLinearMotion::SetPosition(float pos) {
    m_Position = pos;
}

void GeneratedLinearMotion::SetVelocity(float vel) {
    m_Velocity = vel;
}

void GeneratedLinearMotion::SetAcceleration(float acc) {
    m_Acceleration = acc;
}

void GeneratedLinearMotion::Update(float delta_time) {
    m_Velocity += m_Acceleration * delta_time;
    m_Position += m_Velocity * delta_time;
}

} // namespace SZM::Machines
)";
    
    m_ComponentTemplates[MachineComponent::LINEARMOTION] = linear_template;
}

GeneratedCode MachineLearningSystem::GenerateMachineCode(const GeneratedMachine& machine) {
    GeneratedCode code;
    code.code_id = machine.id + "_code";
    
    std::cout << "[MachineLearningSystem] Generating code for: " << machine.name << std::endl;
    
    // Generate header file
    std::ostringstream header;
    header << "#pragma once\n\n";
    header << "#include <string>\n";
    header << "#include <vector>\n";
    header << "#include <map>\n\n";
    header << "namespace SZM::Machines::Generated {\n\n";
    
    // Generate machine class
    header << "// Generated machine: " << machine.name << "\n";
    header << "class " << GenerateClassName(machine.name) << " {\n";
    header << "public:\n";
    header << "    " << GenerateClassName(machine.name) << "();\n";
    header << "    virtual ~" << GenerateClassName(machine.name) << "() = default;\n\n";
    
    // Add methods for each component
    for (const auto& comp : machine.specification.components) {
        header << "    // Component: " << comp.name << "\n";
        for (const auto& param : comp.parameters) {
            header << "    void Set" << param.name << "(float value);\n";
            header << "    float Get" << param.name << "() const;\n";
        }
        header << "\n";
    }
    
    header << "    void Update(float delta_time);\n";
    header << "    void Initialize();\n\n";
    header << "private:\n";
    
    // Add member variables
    for (const auto& comp : machine.specification.components) {
        header << "    // " << comp.name << " variables\n";
        for (const auto& param : comp.parameters) {
            header << "    float m_" << param.name << " = " << param.default_value << "f;\n";
        }
    }
    
    header << "};\n\n} // namespace SZM::Machines::Generated\n";
    
    code.header_files.push_back(GenerateClassName(machine.name) + ".hpp");
    code.class_definitions[GenerateClassName(machine.name) + ".hpp"] = header.str();
    
    // Generate source file
    std::ostringstream source;
    source << "#include \"" << GenerateClassName(machine.name) << ".hpp\"\n\n";
    source << "namespace SZM::Machines::Generated {\n\n";
    
    source << GenerateClassName(machine.name) << "::" << GenerateClassName(machine.name) << "() {\n";
    source << "    Initialize();\n";
    source << "}\n\n";
    
    source << "void " << GenerateClassName(machine.name) << "::Initialize() {\n";
    source << "    // Initialize generated machine\n";
    for (const auto& comp : machine.specification.components) {
        source << "    // " << comp.name << " initialization\n";
    }
    source << "}\n\n";
    
    source << "void " << GenerateClassName(machine.name) << "::Update(float delta_time) {\n";
    source << "    // Update machine simulation\n";
    for (const auto& behavior : machine.behaviors) {
        source << "    // Behavior: " << behavior.name << "\n";
    }
    source << "}\n\n";
    
    // Generate parameter accessors
    for (const auto& comp : machine.specification.components) {
        for (const auto& param : comp.parameters) {
            std::string setter = "Set" + param.name;
            std::string getter = "Get" + param.name;
            
            source << "void " << GenerateClassName(machine.name) << "::" << setter << "(float value) {\n";
            source << "    m_" << param.name << " = value;\n";
            source << "}\n\n";
            
            source << "float " << GenerateClassName(machine.name) << "::" << getter << "() const {\n";
            source << "    return m_" << param.name << ";\n";
            source << "}\n\n";
        }
    }
    
    source << "} // namespace SZM::Machines::Generated\n";
    
    code.source_files.push_back(GenerateClassName(machine.name) + ".cpp");
    code.method_implementations[GenerateClassName(machine.name) + ".cpp"] = source.str();
    
    // Generate CMake snippet
    std::ostringstream cmake;
    cmake << "# Generated machine: " << machine.name << "\n";
    cmake << "set(GENERATED_SOURCES\n";
    cmake << "    ${CMAKE_CURRENT_BINARY_DIR}/" << GenerateClassName(machine.name) << ".cpp\n";
    cmake << ")\n";
    cmake << "add_library(" << GenerateClassName(machine.name) << " STATIC ${GENERATED_SOURCES})\n";
    cmake << "target_include_directories(" << GenerateClassName(machine.name) << " PUBLIC ${CMAKE_CURRENT_SOURCE_DIR})\n";
    
    code.cmake_snippet = cmake.str();
    code.compiles_successfully = false; // Would need actual compilation
    
    return code;
}

GeneratedCode MachineLearningSystem::GenerateComponentCode(
    MachineComponent component_type,
    const std::vector<MachineParameter>& parameters
) {
    GeneratedCode code;
    
    auto it = m_ComponentTemplates.find(component_type);
    if (it != m_ComponentTemplates.end()) {
        code.header_files.push_back("GeneratedComponent.hpp");
        code.source_files.push_back("GeneratedComponent.cpp");
        
        // Use template and customize with parameters
        std::string header = it->second.header_template;
        std::string source = it->second.source_template;
        
        code.class_definitions["GeneratedComponent.hpp"] = header;
        code.method_implementations["GeneratedComponent.cpp"] = source;
    }
    
    return code;
}

bool MachineLearningSystem::CompileGeneratedCode(GeneratedCode& code) {
    std::cout << "[MachineLearningSystem] Compiling generated code..." << std::endl;
    
    // Create temporary directory
    std::filesystem::path temp_dir = std::filesystem::temp_directory_path() / "szm_generated";
    std::filesystem::create_directory(temp_dir);
    
    // Write files
    for (const auto& [filename, content] : code.class_definitions) {
        std::ofstream file(temp_dir / filename);
        file << content;
    }
    
    for (const auto& [filename, content] : code.method_implementations) {
        std::ofstream file(temp_dir / filename);
        file << content;
    }
    
    // In a real implementation, this would invoke the compiler
    // For now, return success
    code.compiles_successfully = true;
    
    std::cout << "[MachineLearningSystem] Code compilation placeholder - would compile in: " 
              << temp_dir.string() << std::endl;
    
    return true;
}

bool MachineLearningSystem::ValidateGeneratedMachine(GeneratedMachine& machine) {
    std::cout << "[MachineLearningSystem] Validating generated machine..." << std::endl;
    
    // Validate against learned patterns
    for (const auto& pattern : m_LearnedPatterns) {
        if (pattern.pattern_type == "parameter_range") {
            // Check if parameters are in valid ranges
            for (const auto& comp : machine.specification.components) {
                for (const auto& param : comp.parameters) {
                    if (pattern.pattern_data.contains(param.name)) {
                        float min_val = pattern.pattern_data[param.name]["min"];
                        float max_val = pattern.pattern_data[param.name]["max"];
                        
                        if (param.current_value < min_val || param.current_value > max_val) {
                            std::cerr << "[MachineLearningSystem] Parameter " << param.name 
                                      << " out of learned range" << std::endl;
                            return false;
                        }
                    }
                }
            }
        }
    }
    
    machine.is_validated = true;
    return true;
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// INTEGRATION
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

bool MachineLearningSystem::IntegrateMachineIntoApp(GeneratedMachine& machine) {
    std::cout << "[MachineLearningSystem] Integrating machine into application..." << std::endl;
    
    // Generate code
    GeneratedCode code = GenerateMachineCode(machine);
    
    // Compile
    if (!CompileGeneratedCode(code)) {
        std::cerr << "[MachineLearningSystem] Failed to compile generated code" << std::endl;
        return false;
    }
    
    // Validate
    if (!ValidateGeneratedMachine(machine)) {
        std::cerr << "[MachineLearningSystem] Generated machine failed validation" << std::endl;
        return false;
    }
    
    // In a real implementation, this would:
    // 1. Write code to the src/Machines/ directory
    // 2. Update CMakeLists.txt
    // 3. Trigger rebuild
    // 4. Load the new machine component dynamically
    
    // ECS Integration (shared with IntegrateMachineJsonIntoApp)
    if (!InstantiateMachineInECS(machine, nullptr)) {
        std::cerr << "[MachineLearningSystem] ECS instantiation failed for '" << machine.name << "'" << std::endl;
        return false;
    }
    
    std::cout << "[MachineLearningSystem] Machine '" << machine.name << "' integrated successfully!" << std::endl;
    
    return true;
}

bool MachineLearningSystem::InstantiateMachineInECS(const GeneratedMachine& machine, json* out_report) {
    auto* scene = SZM::SimulationEngine::GetInstance().GetScene();
    if (!scene) {
        std::cerr << "[MachineLearningSystem] No active Scene found for instantiation." << std::endl;
        if (out_report) {
            *out_report = {
                {"machine_id", machine.id},
                {"machine_name", machine.name},
                {"machine_type", MachineTypeToString(machine.type)},
                {"integrated", false},
                {"error", "No active Scene found for instantiation"},
                {"components", json::array()},
            };
        }
        return false;
    }

    // Parent entity = the machine base.
    // NOTE: Scene::CreateEntity auto-adds Tag+Transform, so Transform must be
    // assigned via GetComponent (a second AddComponent/emplace asserts in EnTT).
    auto machineEntity = scene->CreateEntity(machine.name);
    scene->GetComponent<SZM::SceneGraph::TransformComponent>(machineEntity) =
        SZM::SceneGraph::TransformComponent{};
    SZM::SceneGraph::MeshComponent rootMesh;
    rootMesh.meshId = "primitive_cube";
    scene->AddComponent<SZM::SceneGraph::MeshComponent>(machineEntity, rootMesh);

    json componentsReport = json::array();
    size_t index = 0;
    for (const auto& comp : machine.specification.components) {
        auto compEntity = scene->CreateEntity(comp.name);

        const auto pos = ComponentPosition(comp, index);
        SZM::SceneGraph::TransformComponent xform;
        xform.parentEntity = machineEntity;
        xform.position = {pos[0], pos[1], pos[2]};
        scene->GetComponent<SZM::SceneGraph::TransformComponent>(compEntity) = xform;

        SZM::SceneGraph::PhysicsStateComponent phys;
        json paramsReport = json::object();
        for (const auto& param : comp.parameters) {
            paramsReport[param.name] = param.current_value;
            if (param.name == "power" || param.name == "max_torque" ||
                param.name == "max_speed" || param.name == "spindle_speed") {
                phys.appliedForce = param.current_value;
            }
        }
        scene->AddComponent<SZM::SceneGraph::PhysicsStateComponent>(compEntity, phys);

        SZM::SceneGraph::MeshComponent mesh;
        mesh.meshId = ComponentMeshId(comp.type);
        scene->AddComponent<SZM::SceneGraph::MeshComponent>(compEntity, mesh);

        componentsReport.push_back({
            {"name", comp.name},
            {"type", MachineComponentToString(comp.type)},
            {"entity", static_cast<uint64_t>(compEntity)},
            {"position", {pos[0], pos[1], pos[2]}},
            {"mesh_id", mesh.meshId},
            {"parameters", paramsReport},
        });
        ++index;
    }

    std::cout << "[MachineLearningSystem] Instantiated '" << machine.name << "' as ECS Entities ("
              << componentsReport.size() << " components)." << std::endl;

    if (out_report) {
        *out_report = {
            {"machine_id", machine.id},
            {"machine_name", machine.name},
            {"machine_type", MachineTypeToString(machine.type)},
            {"integrated", true},
            {"parent_entity", static_cast<uint64_t>(machineEntity)},
            {"component_count", componentsReport.size()},
            {"components", componentsReport},
        };
    }
    return true;
}

bool MachineLearningSystem::IntegrateMachineJsonIntoApp(const json& specification_json, json* out_report) {
    // Accept either a bare specification or a full Python /ai/generate entry
    const json& specJson = specification_json.contains("specification")
                               ? specification_json["specification"]
                               : specification_json;

    GeneratedMachine machine;
    machine.specification = ParseMachineSpecification(specJson);
    machine.id = specJson.value("id", specification_json.value("id", GenerateUniqueId()));
    if (machine.specification.id.empty()) machine.specification.id = machine.id;
    machine.name = machine.specification.name;
    machine.type = machine.specification.type;
    machine.confidence_score = specification_json.value("confidence", 0.5f);
    machine.is_validated = true;

    m_GeneratedMachines.push_back(machine);
    return InstantiateMachineInECS(machine, out_report);
}

bool MachineLearningSystem::PushMachineToOmniverse(const GeneratedMachine& machine) {
    std::cout << "[MachineLearningSystem] Generating native C++ USDA and pushing to Omniverse Nucleus..." << std::endl;
    
    // Check if connected
    auto& connector = SZM::Omniverse::OmniverseConnector::GetInstance();
    
    // Generate USDA content natively in C++
    std::ostringstream usda;
    usda << "#usda 1.0\n";
    usda << "(\n";
    usda << "    defaultPrim = \"" << GenerateClassName(machine.name) << "\"\n";
    usda << "    upAxis = \"Z\"\n";
    usda << "    metersPerUnit = 1.0\n";
    usda << ")\n\n";
    
    // Physics Scene
    usda << "def PhysicsScene \"PhysicsScene\"\n";
    usda << "{\n";
    usda << "    vector3f physics:gravityDirection = (0, 0, -1)\n";
    usda << "    float physics:gravityMagnitude = 9.81\n";
    usda << "}\n\n";
    
    // Root Prim
    usda << "def Xform \"" << GenerateClassName(machine.name) << "\"\n";
    usda << "{\n";
    usda << "    rel physics:articulationRoot = </" << GenerateClassName(machine.name) << ">\n\n";
    
    // Generate primitive bodies for components
    float offset_z = 0.0f;
    for (size_t i = 0; i < machine.specification.components.size(); ++i) {
        const auto& comp = machine.specification.components[i];
        std::string comp_name = GenerateClassName(comp.name) + "_" + std::to_string(i);
        
        usda << "    def Cube \"" << comp_name << "\"\n";
        usda << "    {\n";
        usda << "        double size = 0.1\n";
        usda << "        matrix4d xformOp:transform = ( (1, 0, 0, 0), (0, 1, 0, 0), (0, 0, 1, 0), (0, 0, " << offset_z << ", 1) )\n";
        usda << "        uniform token[] xformOpOrder = [\"xformOp:transform\"]\n";
        usda << "        bool physics:collisionEnabled = 1\n";
        usda << "        bool physics:rigidBodyEnabled = 1\n";
        usda << "    }\n\n";
        
        offset_z += 0.1f;
    }
    
    usda << "}\n";
    
    std::string usda_content = usda.str();
    std::vector<uint8_t> buffer(usda_content.begin(), usda_content.end());
    
    std::string remote_name = machine.id + ".usda";
    
    // Push using connector via direct memory buffer stream
    bool success = connector.PushAssetStream(remote_name, buffer);
    
    if (success) {
        std::cout << "[MachineLearningSystem] Native USDA '" << machine.name << "' pushed to Omniverse queue successfully!" << std::endl;
    } else {
        std::cerr << "[MachineLearningSystem] Failed to push machine '" << machine.name << "' to Omniverse." << std::endl;
    }
    
    return success;
}

bool MachineLearningSystem::RegisterMachineComponent(
    const std::string& component_id,
    const GeneratedCode& code
) {
    std::cout << "[MachineLearningSystem] Registering component: " << component_id << std::endl;
    
    // In a real implementation, this would register the component
    // with the simulation engine or component factory
    
    return true;
}

std::string MachineLearningSystem::GetMachineHeader() const {
    std::ostringstream header;
    header << "// Auto-generated machine registry\n";
    header << "#pragma once\n\n";
    header << "#include <map>\n";
    header << "#include <string>\n\n";
    header << "namespace SZM::Machines {\n\n";
    header << "struct MachineRegistry {\n";
    header << "    std::map<std::string, std::string> machines;\n";
    header << "    std::map<std::string, std::string> components;\n";
    header << "};\n\n";
    header << "} // namespace SZM::Machines\n";
    
    return header.str();
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// DATABASE
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

void MachineLearningSystem::AddMachineToDatabase(const MachineSpecification& machine) {
    m_KnownMachines.push_back(machine);
}

std::vector<MachineSpecification> MachineLearningSystem::SearchMachines(
    MachineType type,
    const std::map<std::string, float>& constraints
) {
    std::vector<MachineSpecification> results;
    
    for (const auto& machine : m_KnownMachines) {
        if (machine.type != type && type != MachineType::GENERIC) continue;
        
        bool matches = true;
        for (const auto& [param, value] : constraints) {
            bool found = false;
            for (const auto& comp : machine.components) {
                for (const auto& p : comp.parameters) {
                    if (p.name == param) {
                        if (p.current_value != value) matches = false;
                        found = true;
                        break;
                    }
                }
                if (!found) continue;
            }
            if (!found) matches = false;
        }
        
        if (matches) results.push_back(machine);
    }
    
    return results;
}

MachineSpecification* MachineLearningSystem::FindMachineById(const std::string& id) {
    for (auto& machine : m_KnownMachines) {
        if (machine.id == id) return &machine;
    }
    for (auto& machine : m_GeneratedMachines) {
        if (machine.specification.id == id) return &machine.specification;
    }
    return nullptr;
}

void MachineLearningSystem::UpdateMachineKnowledge(const std::string& machine_id, const json& new_knowledge) {
    auto* machine = FindMachineById(machine_id);
    if (machine) {
        // Update machine with new knowledge
        std::cout << "[MachineLearningSystem] Updated knowledge for machine: " << machine_id << std::endl;
    }
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// EXPORT/IMPORT
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

void MachineLearningSystem::ExportLearnedPatterns(const std::string& filepath) {
    json data;
    
    for (const auto& pattern : m_LearnedPatterns) {
        json p;
        p["id"] = pattern.id;
        p["pattern_type"] = pattern.pattern_type;
        p["description"] = pattern.description;
        p["pattern_data"] = pattern.pattern_data;
        p["confidence"] = pattern.confidence;
        p["occurrence_count"] = pattern.occurrence_count;
        data["patterns"].push_back(p);
    }
    
    std::ofstream file(filepath);
    file << data.dump(2);
    
    std::cout << "[MachineLearningSystem] Exported " << m_LearnedPatterns.size() 
              << " patterns to: " << filepath << std::endl;
}

void MachineLearningSystem::ImportLearnedPatterns(const std::string& filepath) {
    std::ifstream file(filepath);
    if (!file.is_open()) {
        std::cerr << "[MachineLearningSystem] Could not import patterns from: " << filepath << std::endl;
        return;
    }
    
    json data;
    file >> data;
    
    if (data.contains("patterns")) {
        for (const auto& p : data["patterns"]) {
            LearnedPattern pattern;
            pattern.id = p["id"];
            pattern.pattern_type = p["pattern_type"];
            pattern.description = p["description"];
            pattern.pattern_data = p["pattern_data"];
            pattern.confidence = p["confidence"];
            pattern.occurrence_count = p["occurrence_count"];
            m_LearnedPatterns.push_back(pattern);
        }
    }
    
    std::cout << "[MachineLearningSystem] Imported " << data["patterns"].size() 
              << " patterns from: " << filepath << std::endl;
}

void MachineLearningSystem::ExportMachineFamily(const std::string& family_id, const std::string& filepath) {
    auto family = GetMachineFamily(family_id);
    if (family.variant_ids.empty()) return;
    
    json data;
    data["family_id"] = family.id;
    data["family_name"] = family.name;
    data["base_type"] = (int)family.base_type;
    
    for (const auto& vid : family.variant_ids) {
        auto* machine = FindMachineById(vid);
        if (machine) {
            json m;
            m["id"] = machine->id;
            m["name"] = machine->name;
            m["type"] = (int)machine->type;
            data["machines"].push_back(m);
        }
    }
    
    std::ofstream file(filepath);
    file << data.dump(2);
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// QUERY
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

std::vector<LearnedPattern> MachineLearningSystem::FindPatterns(
    const std::string& machine_type,
    const std::string& pattern_category
) {
    std::vector<LearnedPattern> results;
    
    for (const auto& pattern : m_LearnedPatterns) {
        if (pattern_category.empty() || pattern.pattern_type == pattern_category) {
            results.push_back(pattern);
        }
    }
    
    return results;
}

std::map<std::string, std::vector<float>> MachineLearningSystem::PredictParameters(
    MachineType type,
    const std::map<std::string, float>& known_parameters
) {
    std::map<std::string, std::vector<float>> predictions;
    
    // Find machines of the same type
    std::vector<MachineSpecification*> similar_machines;
    for (auto& machine : m_KnownMachines) {
        if (machine.type == type) {
            similar_machines.push_back(&machine);
        }
    }
    
    // Predict unknown parameters based on learned correlations
    for (auto* machine : similar_machines) {
        for (const auto& comp : machine->components) {
            for (const auto& param : comp.parameters) {
                // Check if parameter is known
                if (known_parameters.find(param.name) == known_parameters.end()) {
                    predictions[param.name].push_back(param.current_value);
                }
            }
        }
    }
    
    return predictions;
}

std::vector<std::string> MachineLearningSystem::SuggestImprovements(const std::string& machine_id) {
    std::vector<std::string> suggestions;
    
    auto* machine = FindMachineById(machine_id);
    if (!machine) return suggestions;
    
    // Compare against learned patterns
    for (const auto& pattern : m_LearnedPatterns) {
        if (pattern.pattern_type == "parameter_range") {
            for (const auto& comp : machine->components) {
                for (const auto& param : comp.parameters) {
                    if (pattern.pattern_data.contains(param.name)) {
                        float typical = pattern.pattern_data[param.name]["mean"];
                        float diff = abs(param.current_value - typical);
                        
                        if (diff > typical * 0.2f) { // 20% difference
                            suggestions.push_back(
                                "Parameter '" + param.name + "' differs significantly from typical value. "
                                "Consider adjusting to " + std::to_string(typical)
                            );
                        }
                    }
                }
            }
        }
    }
    
    return suggestions;
}

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// STATISTICS
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

json MachineLearningSystem::GetStatistics() {
    json stats;
    
    stats["total_machines_learned"] = m_KnownMachines.size();
    stats["total_patterns_learned"] = m_LearnedPatterns.size();
    stats["total_families"] = m_MachineFamilies.size();
    stats["total_generated"] = m_GeneratedMachines.size();
    
    // Pattern breakdown
    json pattern_breakdown;
    for (const auto& pattern : m_LearnedPatterns) {
        pattern_breakdown[pattern.pattern_type] = pattern_breakdown.value(pattern.pattern_type, 0) + 1;
    }
    stats["pattern_breakdown"] = pattern_breakdown;
    
    // Component breakdown
    json component_breakdown;
    for (const auto& machine : m_KnownMachines) {
        component_breakdown[std::to_string((int)machine.type)] = machine.components.size();
    }
    stats["component_breakdown"] = component_breakdown;
    
    return stats;
}

int MachineLearningSystem::GetTotalMachinesLearned() { return m_KnownMachines.size(); }
int MachineLearningSystem::GetTotalPatternsLearned() { return m_LearnedPatterns.size(); }
int MachineLearningSystem::GetTotalFamiliesCreated() { return m_MachineFamilies.size(); }
int MachineLearningSystem::GetTotalGeneratedMachines() { return m_GeneratedMachines.size(); }

// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
// HELPER METHODS
// ━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

void MachineLearningSystem::AnalyzeMachineStructure(const MachineSpecification& machine) {
    // Analyze the structure and create patterns
}

void MachineLearningSystem::ExtractBehavioralModel(const MachineSpecification& machine) {
    // Extract behavioral model from simulation data
}

void MachineLearningSystem::GenerateParameterConstraints() {
    // Generate parameter constraints based on learned data
}

void MachineLearningSystem::BuildComponentGraph() {
    // Build component compatibility graph
}

void MachineLearningSystem::ClusterMachinesByType() {
    // Cluster machines by type for family learning
}

void MachineLearningSystem::AnalyzeParameterCorrelations() {
    // Analyze correlations between parameters
}

void MachineLearningSystem::LearnDesignHeuristics() {
    // Learn design heuristics from successful machines
}

std::string MachineLearningSystem::GenerateClassName(const std::string& base_name) {
    std::string result;
    bool capitalize_next = true;
    
    for (char c : base_name) {
        if (c == ' ' || c == '_' || c == '-') {
            capitalize_next = true;
        } else if (capitalize_next) {
            result += toupper(c);
            capitalize_next = false;
        } else {
            result += c;
        }
    }
    
    return "Generated" + result;
}

std::string MachineLearningSystem::GenerateUniqueId() {
    static int counter = 0;
    return "machine_" + std::to_string(++counter) + "_" + 
           std::to_string(std::time(nullptr));
}

} // namespace SZM::AI::Machines
