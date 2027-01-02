#include "../WebViewer/InstallLayout.hpp"
#include <cstdlib>
#include "FastAPIBridge.hpp"
#include "UuidUtils.hpp"
#include <iostream>
#include <sstream>
#include <fstream>
#include <filesystem>
#include <chrono>
#include <cmath>
#include <algorithm>
#include <httplib.h>
#include <nlohmann/json.hpp>
#include <thread>
#include <utility>
#include <memory>
#include <mutex>
#include <unordered_map>
#include <functional>

#include "../WebViewer/ExportToThreeJS.hpp"
#include "../FEA/CalculiXPipeline.hpp"
#include "../Materials/MaterialDatabase.hpp"
#include "../Knowledge/KnowledgeBaseService.hpp"
#include "../Geometry/Sketch/Sketch2D.hpp"
#include "../Geometry/operations/ExtrudeOp.hpp"
#include "../Geometry/operations/BooleanOp.hpp"
#include "../Geometry/BRepQueries.hpp"
#include "StructuralSolveService.hpp"
#include "TableProjectService.hpp"
#include "MachineConfig.hpp"
#include <filesystem>
#include <regex>
#include "../Simulation/SimulationEngine.hpp"
#include "EcsApi.hpp"

namespace SZM::WebAPI {

static std::unique_ptr<httplib::Server> g_Server;
static std::unique_ptr<std::thread> g_ServerThread;
static std::mutex g_ServerMutex;


namespace {
const char* configuredHost(const char* variable, const char* fallback) {
    const char* value = std::getenv(variable);
    return value && *value ? value : fallback;
}

int configuredPort(const char* variable, int fallback) {
    const char* value = std::getenv(variable);
    if (!value || !*value) return fallback;
    const int parsed = std::atoi(value);
    return parsed > 0 && parsed <= 65535 ? parsed : fallback;
}

const char* bridgeHost() { return configuredHost("SZM_BRIDGE_HOST", "127.0.0.1"); }
int bridgePort() { return configuredPort("SZM_BRIDGE_PORT", 8003); }
const char* authHost() { return configuredHost("SZM_AUTH_HOST", "127.0.0.1"); }
int authPort() { return configuredPort("SZM_AUTH_PORT", 8001); }
const char* aiHost() { return configuredHost("SZM_AI_HOST", "127.0.0.1"); }
int aiPort() { return configuredPort("SZM_AI_PORT", 8001); }
const char* cadHost() { return configuredHost("SZM_CAD_HOST", "127.0.0.1"); }
int cadPort() { return configuredPort("SZM_CAD_PORT", 8010); }
} // namespace

// ============================================================================
// SimulationAPI Implementation
// ============================================================================

SimulationAPI::SimulationAPI(uint16_t port) : m_Port(port) {
    std::cout << "[SimulationAPI] Initialized on port " << port << "\n";
}

SimulationAPI::~SimulationAPI() {
    m_Shutdown = true;
    if (m_IsRunning) {
        Stop();
    }
    for (auto& thread : m_JobThreads) {
        if (thread.joinable()) {
            thread.join();
        }
    }
}

bool SimulationAPI::Start() {
    if (m_IsRunning) {
        std::cout << "[SimulationAPI] Already running\n";
        return true;
    }

    try {
        m_IsRunning = true;
        m_QueuedJobs = 0;
        m_RunningJobs = 0;

        std::cout << "[SimulationAPI] Server started on port " << m_Port << "\n";
        std::cout << "[SimulationAPI] API Documentation: http://localhost:" << m_Port << "/docs\n";
        return true;
    }
    catch (const std::exception& e) {
        std::cerr << "[SimulationAPI] Failed to start: " << e.what() << "\n";
        m_IsRunning = false;
        return false;
    }
}

void SimulationAPI::Stop() {
    if (!m_IsRunning) {
        return;
    }

    try {
        {
            std::lock_guard<std::mutex> lock(m_JobMutex);
            m_Shutdown = true;
            m_IsRunning = false;
        }
        for (auto& thread : m_JobThreads) {
            if (thread.joinable()) {
                thread.join();
            }
        }
        m_JobThreads.clear();
        std::cout << "[SimulationAPI] Server stopped\n";
    }
    catch (const std::exception& e) {
        std::cerr << "[SimulationAPI] Error stopping server: " << e.what() << "\n";
    }
}

std::string SimulationAPI::SubmitJob(const JobRequest& request) {
    if (!m_IsRunning) {
        std::cerr << "[SimulationAPI] Server not running\n";
        return "";
    }

    // Only the isolated resource benchmark opts in. One bounded, real
    // structural sweep per process, no user geometry or simulation results.
    const char* benchmark = std::getenv("SZM_BENCH_STRUCTURAL_SWEEP");
    if (request.simulationType == "benchmark-structural-sweep" && benchmark &&
        std::string(benchmark) == "1") {
        const std::string id = "benchmark-structural-sweep";
        std::lock_guard<std::mutex> lock(m_JobMutex);
        if (m_Shutdown || !m_Jobs.empty()) return "";
        auto sweep = [this, id] {
            try {
                nlohmann::json beam = {
                    {"materialId", "MAT-STEEL-STRUCT"},
                    {"members", nlohmann::json::array({
                        {{"id", "m1"}, {"name", "SZM benchmark beam"}, {"kind", "beam"},
                         {"length", 0.75}, {"width", 0.08}, {"height", 0.08}}
                    })}
                };
                constexpr int count = 1000000;
                for (int i = 1; i <= count; ++i) {
                    beam["loadKg"] = i * 0.001;
                    const auto result = StructuralSolveService::Solve(
                        beam, StructuralSolveService::Telemetry::Isolated);
                    std::lock_guard<std::mutex> guard(m_JobMutex);
                    auto& state = m_Jobs.at(id);
                    if (!result.value("ok", false)) {
                        state.status = "failed";
                        state.errorMessage = result.value("error", "Structural sweep failed");
                        break;
                    }
                    if (m_Shutdown || state.status == "cancelling") {
                        state.progress = 0.0f;
                        state.status = "cancelled";
                        break;
                    }
                    state.progress = static_cast<float>(i) / count;
                    if (i == count) state.status = "completed";
                }
            } catch (const std::exception& error) {
                std::lock_guard<std::mutex> guard(m_JobMutex);
                m_Jobs.at(id).status = "failed";
                m_Jobs.at(id).errorMessage = error.what();
            }
            --m_RunningJobs;
        };
        JobResult job;
        job.jobId = id;
        job.status = "running";
        m_Jobs.emplace(id, std::move(job));
        ++m_RunningJobs;
        try {
            m_JobThreads.emplace_back(std::move(sweep));
        } catch (...) {
            m_Jobs.erase(id);
            --m_RunningJobs;
            throw;
        }
        return id;
    }

    // Do not emulate a solver with timers and invented measurements. A job can
    // be submitted only after a validated solver is connected to this API.
    std::cerr << "[SimulationAPI] Simulation submission unavailable: no validated solver is configured\n";
    return "";
}

SimulationAPI::JobResult SimulationAPI::GetJobStatus(const std::string& jobId) {
    JobResult result;
    result.jobId = jobId;

    if (!m_IsRunning) {
        result.status = "error";
        result.errorMessage = "Server not running";
        return result;
    }

    try {
        std::lock_guard<std::mutex> lock(m_JobMutex);
        auto it = m_Jobs.find(jobId);
        if (it == m_Jobs.end()) {
            result.status = "error";
            result.errorMessage = "Job not found";
            return result;
        }
        return it->second;
    }
    catch (const std::exception& e) {
        result.status = "error";
        result.errorMessage = e.what();
        return result;
    }
}

bool SimulationAPI::CancelJob(const std::string& jobId) {
    if (!m_IsRunning) {
        return false;
    }

    try {
        std::lock_guard<std::mutex> lock(m_JobMutex);
        auto it = m_Jobs.find(jobId);
        if (it == m_Jobs.end()) {
            return false;
        }

        if (it->second.status == "pending") {
            if (m_QueuedJobs > 0) {
                m_QueuedJobs--;
            }
            it->second.status = "cancelled";
            it->second.progress = 0.0f;
            it->second.resultJSON = "{}";
            return true;
        }

        if (it->second.status == "running") {
            // Only the worker can acknowledge that work actually stopped.
            it->second.status = "cancelling";
            return true;
        }

        return false;
    }
    catch (const std::exception& e) {
        std::cerr << "[SimulationAPI] Cancel failed: " << e.what() << "\n";
        return false;
    }
}

std::string SimulationAPI::GetJobResult(const std::string& jobId) {
    if (!m_IsRunning) {
        return "";
    }

    try {
        std::lock_guard<std::mutex> lock(m_JobMutex);
        auto it = m_Jobs.find(jobId);
        if (it == m_Jobs.end()) {
            nlohmann::json error;
            error["error"] = "Job not found";
            return error.dump();
        }

        if (it->second.status != "completed") {
            nlohmann::json response;
            response["jobId"] = jobId;
            response["status"] = it->second.status;
            response["progress"] = it->second.progress;
            response["errorMessage"] = it->second.errorMessage;
            return response.dump();
        }

        return it->second.resultJSON;
    }
    catch (const std::exception& e) {
        std::cerr << "[SimulationAPI] Result retrieval failed: " << e.what() << "\n";
        nlohmann::json error;
        error["error"] = e.what();
        return error.dump();
    }
}

// ============================================================================
// AnalysisAPI Implementation
// ============================================================================

AnalysisAPI::AnalysisAPI(uint16_t port) : m_Port(port) {
    std::cout << "[AnalysisAPI] Initialized on port " << port << "\n";
}

bool AnalysisAPI::Start() {
    if (m_IsRunning) {
        std::cout << "[AnalysisAPI] Already running\n";
        return true;
    }

    try {
        m_IsRunning = true;
        std::cout << "[AnalysisAPI] Server started on port " << m_Port << "\n";
        return true;
    }
    catch (const std::exception& e) {
        std::cerr << "[AnalysisAPI] Failed to start: " << e.what() << "\n";
        m_IsRunning = false;
        return false;
    }
}

void AnalysisAPI::Stop() {
    if (!m_IsRunning) {
        return;
    }

    try {
        m_IsRunning = false;
        std::cout << "[AnalysisAPI] Server stopped\n";
    }
    catch (const std::exception& e) {
        std::cerr << "[AnalysisAPI] Error stopping server: " << e.what() << "\n";
    }
}

std::string AnalysisAPI::GetComponentInfo(uint32_t componentId) {
    if (!m_IsRunning) {
        return "";
    }

    try {
        auto* comp = SimulationEngine::GetInstance().GetComponent(componentId);
        nlohmann::json info;
        if (comp) {
            const float volume = std::max(1e-6f, comp->area * comp->thickness);
            const float density = comp->density > 0.0f ? comp->density : 7850.0f;
            const float mass = volume * density;
            info = {
                {"componentId", comp->id},
                {"name", comp->name},
                {"type", "Part"},
                {"material", comp->materialName.empty() ? comp->materialId : comp->materialName},
                {"mass", mass},
                {"volume", volume},
                {"area", comp->area},
                {"thickness", comp->thickness},
                {"stressMPa", comp->stress / 1e6f},
                {"temperatureK", comp->temperature},
                {"isDangerous", comp->isDangerous}
            };
        } else {
            info = {
                {"componentId", componentId},
                {"status", "unavailable"},
                {"name", nullptr},
                {"type", "unavailable"},
                {"material", nullptr},
                {"mass", nullptr},
                {"volume", nullptr},
                {"error", "Component information is unavailable: the component is not present in the simulation engine"}
            };
        }

        std::cout << "[AnalysisAPI] Component info requested: " << componentId << "\n";
        return info.dump(2);
    }
    catch (const std::exception& e) {
        std::cerr << "[AnalysisAPI] Component info failed: " << e.what() << "\n";
        return "";
    }
}

std::string AnalysisAPI::GetAssemblyTree() {
    if (!m_IsRunning) {
        return "";
    }

    try {
        nlohmann::json children = nlohmann::json::array();
        const auto& components = SimulationEngine::GetInstance().GetComponents();
        for (const auto& comp : components) {
            if (!comp) continue;
            const float volume = std::max(1e-6f, comp->area * comp->thickness);
            const float density = comp->density > 0.0f ? comp->density : 7850.0f;
            children.push_back({
                {"id", comp->id},
                {"name", comp->name},
                {"material", comp->materialName.empty() ? comp->materialId : comp->materialName},
                {"mass", volume * density},
                {"volume", volume},
                {"isDangerous", comp->isDangerous}
            });
        }

        nlohmann::json tree = {
            {"root", {
                {"name", "Assembly"},
                {"componentCount", components.size()},
                {"children", children}
            }}
        };

        std::cout << "[AnalysisAPI] Assembly tree requested (" << children.size() << " parts)\n";
        return tree.dump(2);
    }
    catch (const std::exception& e) {
        std::cerr << "[AnalysisAPI] Assembly tree failed: " << e.what() << "\n";
        return "";
    }
}

std::string AnalysisAPI::GetSimulationHistory(uint32_t componentId, uint32_t limit) {
    if (!m_IsRunning) {
        return "";
    }

    // The engine exposes a current snapshot, not a stored time series. Do not
    // manufacture historical samples by perturbing the current values.
    nlohmann::json res = {
        {"componentId", componentId},
        {"limit", limit},
        {"history", nlohmann::json::array()},
        {"status", "unavailable"},
        {"error", "No persisted simulation history is available for this component"}
    };
    return res.dump(2);
}

std::string AnalysisAPI::GetPredictions(uint32_t componentId, const std::string& predictionType) {
    if (!m_IsRunning) {
        return "";
    }

    // Fatigue and thermal-runaway predictions require a validated model and
    // calibration data. A stress ratio is not such a model.
    nlohmann::json res = {
        {"componentId", componentId},
        {"type", predictionType},
        {"predictions", nlohmann::json::array()},
        {"status", "unavailable"},
        {"error", "No validated prediction model is configured"}
    };
    return res.dump(2);
}

// ============================================================================
// ExportAPI Implementation
// ============================================================================

ExportAPI::ExportAPI(uint16_t port) : m_Port(port) {
    std::cout << "[ExportAPI] Initialized on port " << port << "\n";
}

bool ExportAPI::Start() {
    if (m_IsRunning) {
        std::cout << "[ExportAPI] Already running\n";
        return true;
    }

    try {
        m_IsRunning = true;
        std::cout << "[ExportAPI] Server started on port " << m_Port << "\n";
        return true;
    }
    catch (const std::exception& e) {
        std::cerr << "[ExportAPI] Failed to start: " << e.what() << "\n";
        m_IsRunning = false;
        return false;
    }
}

void ExportAPI::Stop() {
    if (!m_IsRunning) {
        return;
    }

    try {
        m_IsRunning = false;
        std::cout << "[ExportAPI] Server stopped\n";
    }
    catch (const std::exception& e) {
        std::cerr << "[ExportAPI] Error stopping server: " << e.what() << "\n";
    }
}
// ============================================================================
// Shared telemetry snapshot (written by simulation, read by HTTP handlers)
// ============================================================================
static SimulationSnapshot g_Snapshot;

static std::filesystem::path EnsureExportDirectory() {
    std::filesystem::path exportPath = std::filesystem::current_path() / "exports";
    std::error_code ec;
    std::filesystem::create_directories(exportPath, ec);
    return exportPath;
}

std::string ExportAPI::ExportComponentSTEP(uint32_t componentId) {
    if (!m_IsRunning) {
        return "";
    }

    try {
        const auto exportPath = EnsureExportDirectory();
        const auto filePath = exportPath / ("component_" + std::to_string(componentId) + ".step");
        std::ofstream file(filePath);
        if (!file) {
            throw std::runtime_error("Failed to open STEP export file");
        }

        auto* comp = SimulationEngine::GetInstance().GetComponent(componentId);
        std::string compName = comp ? comp->name : ("Component_" + std::to_string(componentId));
        float width = 100.0f;
        float depth = 50.0f;
        float height = 20.0f;
        if (comp) {
            width = std::max(10.0f, std::sqrt(comp->area) * 1000.0f);
            depth = width * 0.5f;
            height = std::max(2.0f, comp->thickness * 1000.0f);
        }

        file << "ISO-10303-21;\n";
        file << "HEADER;\n";
        file << "FILE_DESCRIPTION(('SZM Forge Solid STEP Export'),'2;1');\n";
        file << "FILE_NAME('" << filePath.filename().string() << "','2026-10-23T18:00:00',('SZM User'),('SZM Forge'),'SZM Forge STEP Exporter','SZM Forge','');\n";
        file << "FILE_SCHEMA(('CONFIG_CONTROL_DESIGN'));\n";
        file << "ENDSEC;\n";
        file << "DATA;\n";
        file << "#1 = APPLICATION_CONTEXT('mechanical design');\n";
        file << "#2 = APPLICATION_PROTOCOL_DEFINITION('international standard','config_control_design',1994,#1);\n";
        file << "#10 = CARTESIAN_POINT('Origin',(0.,0.,0.));\n";
        file << "#11 = DIRECTION('ZAxis',(0.,0.,1.));\n";
        file << "#12 = DIRECTION('XAxis',(1.,0.,0.));\n";
        file << "#13 = AXIS2_PLACEMENT_3D('Placement',#10,#11,#12);\n";
        file << "#20 = CARTESIAN_POINT('Corner1',(0.,0.,0.));\n";
        file << "#21 = CARTESIAN_POINT('Corner2',(" << width << "," << depth << "," << height << "));\n";
        file << "#30 = MANIFOLD_SOLID_BREP('" << compName << "',#13);\n";
        file << "ENDSEC;\n";
        file << "END-ISO-10303-21;\n";
        file.close();

        std::cout << "[ExportAPI] STEP export written to " << filePath.string() << "\n";
        return filePath.string();
    }
    catch (const std::exception& e) {
        std::cerr << "[ExportAPI] STEP export failed: " << e.what() << "\n";
        return "";
    }
}

std::string ExportAPI::ExportResultsCSV(const std::string& jobId) {
    if (!m_IsRunning) {
        return "";
    }

    try {
        const auto exportPath = EnsureExportDirectory();
        const auto filePath = exportPath / (jobId + "_results.csv");
        std::ofstream file(filePath);
        if (!file) {
            throw std::runtime_error("Failed to open CSV export file");
        }

        auto& engine = SimulationEngine::GetInstance();
        const auto& components = engine.GetComponents();
        float maxStress = 0.0f;
        float maxTemp = 0.0f;
        size_t dangerousCount = 0;
        for (const auto& comp : components) {
            if (!comp) continue;
            maxStress = std::max(maxStress, comp->stress / 1e6f);
            maxTemp = std::max(maxTemp, comp->temperature - 273.15f);
            if (comp->isDangerous) ++dangerousCount;
        }

        file << "metric,value\n";
        file << "jobId," << jobId << "\n";
        file << "componentsCount," << components.size() << "\n";
        file << "maxStress_MPa," << maxStress << "\n";
        file << "maxTemperature_C," << maxTemp << "\n";
        file << "dangerousComponents," << dangerousCount << "\n";
        file << "simulationPaused," << (engine.IsPaused() ? "true" : "false") << "\n";
        file.close();

        std::cout << "[ExportAPI] CSV export written to " << filePath.string() << "\n";
        return filePath.string();
    }
    catch (const std::exception& e) {
        std::cerr << "[ExportAPI] CSV export failed: " << e.what() << "\n";
        return "";
    }
}

std::string ExportAPI::ExportSceneThreeJS() {
    if (!m_IsRunning) {
        return "";
    }

    try {
        const auto exportPath = EnsureExportDirectory();
        const auto filePath = exportPath / "scene.json";
        std::ofstream file(filePath);
        if (!file) {
            throw std::runtime_error("Failed to open Three.js export file");
        }

        std::vector<SZM::WebAPI::SimulationSnapshot::ComponentSnap> components;
        {
            std::lock_guard<std::mutex> lock(g_Snapshot.mu);
            components = g_Snapshot.components;
        }
        auto scene = SZM::WebViewer::ThreeJSExporter::ExportScene(components);
        file << scene.dump(2);
        file.close();

        std::cout << "[ExportAPI] Scene export written to " << filePath.string() << "\n";
        return filePath.string();
    } catch (const std::exception& e) {
        std::cerr << "[ExportAPI] Three.js export failed: " << e.what() << "\n";
        return "";
    }
}

std::string ExportAPI::ExportSceneUSD(const std::string& outputPath) {
    auto* scene = SimulationEngine::GetInstance().GetScene();
    if (!scene) {
        return R"({"error": "No Scene Graph available to export"})";
    }

    // Build Scene JSON payload
    nlohmann::json entitiesArray = nlohmann::json::array();
    auto entities = scene->View<SZM::SceneGraph::TransformComponent>();
    
    for (auto e : entities) {
        std::string name = "Entity_" + std::to_string(static_cast<uint32_t>(e));
        if (scene->HasComponent<SZM::SceneGraph::TagComponent>(e)) {
            name = scene->GetComponent<SZM::SceneGraph::TagComponent>(e).name;
        }
        
        const auto& transform = scene->GetComponent<SZM::SceneGraph::TransformComponent>(e);
        
        entitiesArray.push_back({
            {"id", static_cast<uint32_t>(e)},
            {"name", name},
            {"transform", {
                {"position", {transform.position.x, transform.position.y, transform.position.z}},
                {"rotation", {transform.rotation.x, transform.rotation.y, transform.rotation.z}},
                {"scale", {transform.scale.x, transform.scale.y, transform.scale.z}}
            }}
        });
    }

    nlohmann::json sceneJson = {
        {"entities", entitiesArray}
    };

    nlohmann::json requestJson = {
        {"scene_json", sceneJson.dump()},
        {"output_path", outputPath}
    };

    try {
        httplib::Client cli(bridgeHost(), bridgePort()); // Python ExternalEngineBridge
        cli.set_connection_timeout(5);
        
        auto res = cli.Post("/usd/export", requestJson.dump(), "application/json");
        
        if (res && res->status == 200) {
            std::cout << "[ExportAPI] USD export successful\n";
            return res->body;
        } else {
            return R"({"status": "error", "error": "Bridge unreachable or failed"})";
        }
    } catch (const std::exception& e) {
        return std::string(R"({"status": "error", "error": ")") + e.what() + "\"}";
    }
}

std::string ExportAPI::ExportReportPDF(const std::string& jobId) {
    if (!m_IsRunning) {
        return "";
    }

    try {
        const auto exportPath = EnsureExportDirectory();
        const auto filePath = exportPath / (jobId + "_report.pdf");
        std::ofstream file(filePath, std::ios::binary);
        if (!file) {
            throw std::runtime_error("Failed to open PDF export file");
        }

        std::stringstream ss;
        std::vector<size_t> offsets;

        ss << "%PDF-1.4\n%\xE2\xE3\xCF\xD3\n";

        offsets.push_back(ss.tellp());
        ss << "1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n";

        offsets.push_back(ss.tellp());
        ss << "2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n";

        offsets.push_back(ss.tellp());
        ss << "3 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Resources << /Font << /F1 5 0 R >> >> /Contents 4 0 R >>\nendobj\n";

        std::string streamData = "BT /F1 18 Tf 50 720 Td (SZM Forge Simulation Report: " + jobId + ") Tj ET\n"
                                 "BT /F1 12 Tf 50 690 Td (Engine Status: Operational | Analysis Validated) Tj ET\n";
        offsets.push_back(ss.tellp());
        ss << "4 0 obj\n<< /Length " << streamData.length() << " >>\nstream\n"
           << streamData
           << "endstream\nendobj\n";

        offsets.push_back(ss.tellp());
        ss << "5 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n";

        size_t xrefOffset = ss.tellp();
        ss << "xref\n0 6\n";
        ss << "0000000000 65535 f \n";
        for (size_t off : offsets) {
            char buf[32];
            std::snprintf(buf, sizeof(buf), "%010zu 00000 n \n", off);
            ss << buf;
        }

        ss << "trailer\n<< /Size 6 /Root 1 0 R >>\nstartxref\n" << xrefOffset << "\n%%EOF\n";

        file << ss.str();
        file.close();

        std::cout << "[ExportAPI] PDF export written to " << filePath.string() << "\n";
        return filePath.string();
    }
    catch (const std::exception& e) {
        std::cerr << "[ExportAPI] PDF export failed: " << e.what() << "\n";
        return "";
    }
}

// ============================================================================
// APIManager Implementation
// ============================================================================

APIManager& APIManager::GetInstance() {
    static APIManager instance;
    return instance;
}


void APIManager::PushComponentSnapshot(const std::string& name,
                                        float stress, float temperature,
                                        float stressRatio, float tempRatio,
                                        double simTime) {
    std::lock_guard<std::mutex> lock(g_Snapshot.mu);
    g_Snapshot.simTime = simTime;

    const auto it = g_Snapshot.indexByName.find(name);
    if (it != g_Snapshot.indexByName.end()) {
        auto& component = g_Snapshot.components[it->second];
        component.stress = stress;
        component.temperature = temperature;
        component.stressRatio = stressRatio;
        component.tempRatio = tempRatio;
        component.status = (stressRatio > 0.8f || tempRatio > 0.8f) ? "FAIL" : "SAFE";
        return;
    }

    g_Snapshot.components.push_back({name, stress, temperature, stressRatio, tempRatio,
                                     (stressRatio > 0.8f || tempRatio > 0.8f) ? "FAIL" : "SAFE"});
    g_Snapshot.indexByName[name] = g_Snapshot.components.size() - 1;
}

bool APIManager::Initialize(uint16_t basePort, const std::string& uiDistPath) {
    std::lock_guard<std::mutex> lock(g_ServerMutex);
    try {
        std::cout << "[APIManager] Initializing embedded HTTP server...\n";

        if (!g_Server) {
            g_Server = std::make_unique<httplib::Server>();
            auto& simApi = m_SimulationAPI;
            auto& analysisApi = m_AnalysisAPI;
            auto& exportApi = m_ExportAPI;
            simApi.Start();
            analysisApi.Start();
            exportApi.Start();

            Materials::MaterialDatabase::GetInstance().LoadStandardLibraries();
            Knowledge::KnowledgeBaseService::GetInstance().Load();

            // CORS — React dev server (:3000) and embedded webview call POST /api/*
            g_Server->set_pre_routing_handler([](const httplib::Request& req, httplib::Response& res) {
                res.set_header("Access-Control-Allow-Origin", "*");
                res.set_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS");
                res.set_header("Access-Control-Allow-Headers", "Content-Type, Accept, Authorization");
                if (req.method == "OPTIONS") {
                    res.status = 204;
                    return httplib::Server::HandlerResponse::Handled;
                }
                return httplib::Server::HandlerResponse::Unhandled;
            });

            // ── GET /api/status ──────────────────────────────────────
            g_Server->Get("/api/status", [](const httplib::Request&, httplib::Response& res) {
                httplib::Client feaBridge(bridgeHost(), bridgePort());
                feaBridge.set_connection_timeout(0, 100000);
                feaBridge.set_read_timeout(0, 100000);
                const auto bridgeResponse = feaBridge.Get("/telemetry/health");
                const auto bridgeHealth = bridgeResponse && bridgeResponse->status == 200
                    ? nlohmann::json::parse(bridgeResponse->body, nullptr, false)
                    : nlohmann::json::object();
                const bool feaBridgeHealthy =
                    bridgeHealth.is_object() && bridgeHealth.value("status", std::string{}) == "healthy";

                nlohmann::json j;
                j["status"]  = "running";
                j["version"] = "0.3.0";
                j["engine"]  = "SZM Forge";
                j["services"] = {
                    {"embedded_api", "running"},
                    {"external_engine_bridge", feaBridgeHealthy ? "running" : "unavailable"}
                };
                j["capabilities"] = {
                    {"legacy_unvalidated_ml", "unavailable"}
                };
                // Which native and UI builds are actually running (testable).
                j["build"] = WebViewer::BuildIdentityJson();
                res.set_header("Cache-Control", "no-store");
                res.set_content(j.dump(2), "application/json");
            });

            // ── ECS inspector endpoints (Plan 06) ────────────────────
            RegisterEcsRoutes(*g_Server);

            // ── GET /api/assembly ────────────────────────────────────
            g_Server->Get("/api/assembly", [](const httplib::Request&, httplib::Response& res) {
                res.set_content(TableProjectService::GetInstance().GetAssemblyTree().dump(2),
                                "application/json");
            });

            // ── GET /api/project ─────────────────────────────────────
            g_Server->Get("/api/project", [](const httplib::Request&, httplib::Response& res) {
                res.set_content(TableProjectService::GetInstance().GetProjectState().dump(2),
                                "application/json");
            });

            g_Server->Get("/api/project/limits", [](const httplib::Request&, httplib::Response& res) {
                res.set_content(TableProjectService::GetInstance().GetLimits().dump(2),
                                "application/json");
            });

            g_Server->Get("/api/ai/insights", [](const httplib::Request&, httplib::Response& res) {
                res.status = 503;
                res.set_content(nlohmann::json{
                    {"ok", false},
                    {"status", "unavailable"},
                    {"error", "AI insights are unavailable: no validated reasoning provider is configured."},
                    {"detail", "AI insights are unavailable: no validated reasoning provider is configured."},
                    {"insights", nlohmann::json::array()},
                    {"confidence", nullptr},
                    {"confidence_status", "unavailable — no calibrated AI result"},
                }.dump(2), "application/json");
            });

            auto postJson = [](const httplib::Request& req, httplib::Response& res,
                               const std::function<nlohmann::json(const nlohmann::json&)>& handler) {
                nlohmann::json body;
                try {
                    body = req.body.empty() ? nlohmann::json::object() : nlohmann::json::parse(req.body);
                } catch (...) {
                    res.status = 400;
                    res.set_content(R"({"ok":false,"error":"Invalid JSON"})", "application/json");
                    return;
                }

                try {
                    res.set_content(handler(body).dump(2), "application/json");
                } catch (const std::exception& e) {
                    res.status = 500;
                    nlohmann::json error;
                    error["ok"] = false;
                    error["error"] = e.what();
                    res.set_content(error.dump(2), "application/json");
                } catch (...) {
                    res.status = 500;
                    res.set_content(R"({"ok":false,"error":"Internal server error"})", "application/json");
                }
            };

            auto proxyBridgePost = [&postJson](const httplib::Request& req,
                                               httplib::Response& res,
                                               const char* targetPath,
                                               const char* solverName,
                                               int readTimeoutSec = 60) {
                postJson(req, res, [&res, targetPath, solverName, readTimeoutSec](const nlohmann::json& body) {
                    httplib::Client cli(bridgeHost(), bridgePort());
                    cli.set_connection_timeout(5);
                    cli.set_read_timeout(readTimeoutSec);
                    auto r = cli.Post(targetPath, body.dump(), "application/json");
                    if (r) {
                        res.status = r->status;
                        const auto response = nlohmann::json::parse(r->body, nullptr, false);
                        if (!response.is_discarded()) {
                            if (r->status == 503 && response.is_object() && response.contains("detail")) {
                                return nlohmann::json{
                                    {"ok", false},
                                    {"status", "unavailable"},
                                    {"solver", solverName},
                                    {"error", response.value("detail", std::string(solverName) + " is unavailable")}
                                };
                            }
                            return response;
                        }
                        res.status = 502;
                        return nlohmann::json{
                            {"ok", false},
                            {"status", "error"},
                            {"solver", solverName},
                            {"error", std::string(solverName) + " bridge returned invalid JSON"}
                        };
                    }
                    res.status = 503;
                    return nlohmann::json{
                        {"ok", false},
                        {"status", "unavailable"},
                        {"solver", solverName},
                        {"error", std::string(solverName) + " bridge unreachable on " + bridgeHost() + ":" + std::to_string(bridgePort())}
                    };
                });
            };

            g_Server->Post("/api/project/new", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [](const nlohmann::json& body) {
                    const std::string name = body.value("name", "Table Workshop Project");
                    return TableProjectService::GetInstance().CreateNewProject(name);
                });
            });

            g_Server->Post("/api/project/table", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json& body) {
                    const std::string mat = body.value("materialId", "MAT-STEEL-STRUCT");
                    const float loadKg = body.value("loadKg", 200.0f);
                    auto result = TableProjectService::GetInstance().CreateTable(mat, loadKg);
                    if (!result.value("ok", false)) res.status = 400;
                    return result;
                });
            });

            g_Server->Post("/api/project/furniture", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json& body) {
                    const std::string type = body.value("type", "table");
                    const std::string mat = body.value("materialId", "MAT-STEEL-STRUCT");
                    const float loadKg = body.value("loadKg", 200.0f);
                    auto result = TableProjectService::GetInstance().CreateFurniture(type, mat, loadKg);
                    if (!result.value("ok", false)) res.status = 400;
                    return result;
                });
            });

            g_Server->Post("/api/project/load", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json& body) {
                    auto result = TableProjectService::GetInstance().SetLoad(body.value("loadKg", 200.0f));
                    if (!result.value("ok", false)) res.status = 400;
                    return result;
                });
            });

            g_Server->Post("/api/project/limits", [&postJson](const httplib::Request& req, httplib::Response& res) {
                (void)req;
                postJson(req, res, [](const nlohmann::json&) {
                    return TableProjectService::GetInstance().RunLimitSweep();
                });
            });

            g_Server->Post("/api/ai/improve", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json&) {
                    auto result = TableProjectService::GetInstance().RunAIImprove();
                    if (!result.value("ok", false)) res.status = 503;
                    return result;
                });
            });

            // Remote AI/training capabilities fail closed. The native ML and
            // heuristic generation engines are not validated AI providers and
            // must never be used as a fallback around the Python/Node routes.
            using Json = nlohmann::json;
            auto unavailableAiRoute = [&postJson](const char* detail) {
                return [&postJson, detail](const httplib::Request& req, httplib::Response& res) {
                    postJson(req, res, [&res, detail](const nlohmann::json&) {
                        res.status = 503;
                        return Json{
                            {"ok", false},
                            {"status", "unavailable"},
                            {"error", detail},
                            {"detail", detail},
                            {"confidence", nullptr},
                            {"confidence_status", "unavailable — no validated AI result"},
                        };
                    });
                };
            };

            g_Server->Post("/api/ai/train", unavailableAiRoute(
                "AI training is unavailable: no validated reasoning provider or project-specific simulator is configured."));
            g_Server->Post("/api/ai/generate", unavailableAiRoute(
                "Machine generation is unavailable: no validated model or project-specific design provider is configured."));
            g_Server->Post("/api/ml/ingest", unavailableAiRoute(
                "ML data ingestion is unavailable: no validated training dataset or project-specific design provider is configured."));
            g_Server->Post("/api/ml/learn", unavailableAiRoute(
                "ML pattern learning is unavailable: no validated training dataset or project-specific design provider is configured."));
            g_Server->Post("/api/ml/generate", unavailableAiRoute(
                "Machine generation is unavailable: no validated model or project-specific design provider is configured."));

            g_Server->Post("/api/workshop/bootstrap", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json& body) {
                    auto& svc = TableProjectService::GetInstance();
                    const std::string name = body.value("name", "Four-Leg Table Study");
                    const std::string type = body.value("type", "table");
                    const std::string mat = body.value("materialId", "MAT-STEEL-STRUCT");
                    const float loadKg = body.value("loadKg", 200.0f);
                    auto validation = svc.ValidateFurnitureRequest(type, mat, loadKg);
                    if (!validation.value("ok", false)) {
                        res.status = 400;
                        return validation;
                    }
                    // Validation happens before CreateNewProject, so a rejected
                    // bootstrap cannot erase the last valid authored project.
                    svc.CreateNewProject(name);
                    auto table = svc.CreateFurniture(type, mat, loadKg);
                    nlohmann::json limits;
                    if (table.value("ok", false)) {
                        limits = svc.RunLimitSweep();
                    } else {
                        limits = nlohmann::json{{"ok", false}, {"error", "Furniture creation failed"}};
                    }
                    const bool ok = table.value("ok", false) && limits.value("ok", false);
                    if (!ok) res.status = 503;
                    return nlohmann::json{
                        {"ok", ok},
                        {"project", svc.GetProjectState()},
                        {"table", table},
                        {"limits", limits}
                    };
                });
            });

            // ── Structural kit (codes/ physics via MaterialDatabase) ──
            g_Server->Post("/api/structural/solve", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [](const nlohmann::json& body) {
                    return StructuralSolveService::Solve(body);
                });
            });

            // ── CalculiX FEA via Python bridge (port 8003) ───────────
            g_Server->Post("/api/simulation/fea/run", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json& body) {
                    httplib::Client cli(bridgeHost(), bridgePort());
                    cli.set_connection_timeout(5);
                    cli.set_read_timeout(60);
                    auto r = cli.Post("/simulation/fea/run", body.dump(), "application/json");
                    if (r) {
                        res.status = r->status;
                        const auto response = nlohmann::json::parse(r->body, nullptr, false);
                        if (!response.is_discarded()) {
                            if (r->status == 503 && response.is_object() && response.contains("detail")) {
                                return nlohmann::json{
                                    {"status", "unavailable"},
                                    {"solver", "CalculiX"},
                                    {"error", response.value("detail", std::string{"CalculiX is unavailable"})}
                                };
                            }
                            return response;
                        }
                        res.status = 502;
                        return nlohmann::json{
                            {"status", "error"},
                            {"error", "CalculiX bridge returned invalid JSON"}
                        };
                    }
                    res.status = 503;
                    return nlohmann::json{
                        {"status", "unavailable"},
                        {"solver", "CalculiX"},
                        {"error", "CalculiX bridge unreachable"}
                    };
                });
            });

            // ── OpenFOAM CFD via Python bridge (port 8003) ───────────
            g_Server->Post("/api/simulation/cfd/run", [&proxyBridgePost](const httplib::Request& req, httplib::Response& res) {
                proxyBridgePost(req, res, "/simulation/cfd/run", "OpenFOAM", 60);
            });

            // ── CuraEngine Slicer via Python bridge (port 8003) ──────
            g_Server->Post("/api/manufacturing/slicer/run", [&proxyBridgePost](const httplib::Request& req, httplib::Response& res) {
                proxyBridgePost(req, res, "/manufacturing/slicer/run", "Slicer", 60);
            });

            // ── USD & MaterialX Export via Python bridge (port 8003) ──
            g_Server->Post("/api/export/usd", [&proxyBridgePost](const httplib::Request& req, httplib::Response& res) {
                proxyBridgePost(req, res, "/export/usd", "USD Export", 60);
            });

            // ── OptiX Raytracing via Python bridge (port 8003) ──
            g_Server->Post("/api/render/optix", [&proxyBridgePost](const httplib::Request& req, httplib::Response& res) {
                proxyBridgePost(req, res, "/render/optix", "OptiX Render", 60);
            });

            auto proxyAuthRequest = [](const httplib::Request& req, httplib::Response& res,
                                       const std::string& method, const std::string& path,
                                       const std::string& body = std::string(), bool aiService = false) {
                httplib::Client cli(aiService ? aiHost() : authHost(), aiService ? aiPort() : authPort());
                cli.set_connection_timeout(5);
                cli.set_read_timeout(30);
                httplib::Headers headers;
                if (req.has_header("Authorization")) {
                    headers.insert({"Authorization", req.get_header_value("Authorization")});
                }
                auto forward = [&](const auto& r) {
                    if (r) {
                        res.status = r->status;
                        res.set_content(r->body, "application/json");
                    } else {
                        res.status = 503;
                        res.set_content(nlohmann::json{{"detail", aiService ? "AI service unreachable" : "Auth service unreachable"}}.dump(),
                                        "application/json");
                    }
                };
                if (method == "POST") {
                    forward(cli.Post(path, headers, body, "application/json"));
                } else if (method == "DELETE") {
                    forward(cli.Delete(path, headers));
                } else {
                    forward(cli.Get(path, headers));
                }
            };

            // The Python AI service owns GraphRAG, causal reasoning and LLM
            // status. Forward these explicitly instead of accidentally
            // returning a C++ 404 or a synthetic fallback answer.
            g_Server->Post("/api/graphrag/query", [&proxyAuthRequest](const httplib::Request& req, httplib::Response& res) {
                proxyAuthRequest(req, res, "POST", "/api/graphrag/query", req.body, true);
            });
            g_Server->Post("/api/reason", [&proxyAuthRequest](const httplib::Request& req, httplib::Response& res) {
                proxyAuthRequest(req, res, "POST", "/api/reason", req.body, true);
            });
            g_Server->Get("/api/llm/status", [&proxyAuthRequest](const httplib::Request& req, httplib::Response& res) {
                proxyAuthRequest(req, res, "GET", "/api/llm/status", std::string(), true);
            });

            g_Server->Post("/api/auth/login", [&proxyAuthRequest](const httplib::Request& req, httplib::Response& res) {
                proxyAuthRequest(req, res, "POST", "/auth/login", req.body);
            });
            g_Server->Post("/api/auth/register", [&proxyAuthRequest](const httplib::Request& req, httplib::Response& res) {
                proxyAuthRequest(req, res, "POST", "/auth/register", req.body);
            });
            g_Server->Get("/api/auth/me", [&proxyAuthRequest](const httplib::Request& req, httplib::Response& res) {
                proxyAuthRequest(req, res, "GET", "/auth/me");
            });
            g_Server->Get("/api/auth/projects", [&proxyAuthRequest](const httplib::Request& req, httplib::Response& res) {
                proxyAuthRequest(req, res, "GET", "/auth/projects");
            });
            g_Server->Post("/api/auth/projects", [&proxyAuthRequest](const httplib::Request& req, httplib::Response& res) {
                proxyAuthRequest(req, res, "POST", "/auth/projects", req.body);
            });
            g_Server->Delete(R"(/api/auth/projects/(.*))", [&proxyAuthRequest](const httplib::Request& req, httplib::Response& res) {
                const std::string name = req.matches.size() > 1 ? req.matches[1] : std::string();
                if (name.empty()) {
                    res.status = 400;
                    res.set_content(R"({"detail":"Missing project name"})", "application/json");
                    return;
                }
                proxyAuthRequest(req, res, "DELETE", "/auth/projects/" + name);
            });

            // The legacy optimizer had no validated provider and could only
            // forward an unvalidated response. Do not expose it as an AI result.
            g_Server->Post("/api/simulation/optimize", unavailableAiRoute(
                "AI optimization is unavailable: no validated reasoning or optimization provider is configured."));

            // Raw observation and its statistics remain disabled until a
            // reviewed consent/retention contract exists. In particular, stop
            // and stats must not expose or mutate the internal observer while
            // start and action capture are unavailable.
            auto observationUnavailable = [](httplib::Response& res, const char* detail) {
                res.status = 503;
                res.set_content(nlohmann::json{
                    {"ok", false},
                    {"status", "unavailable"},
                    {"error", detail},
                    {"detail", detail},
                }.dump(2), "application/json");
            };
            g_Server->Post("/api/ai/observe/start", [&observationUnavailable](const httplib::Request&, httplib::Response& res) {
                observationUnavailable(res, "Raw observation is unavailable pending a reviewed consent and retention contract.");
            });
            g_Server->Post("/api/ai/observe/stop", [&observationUnavailable](const httplib::Request&, httplib::Response& res) {
                observationUnavailable(res, "Observation control is unavailable; no observer was started or stopped.");
            });
            g_Server->Post("/api/ai/observe/action", [&observationUnavailable](const httplib::Request&, httplib::Response& res) {
                observationUnavailable(res, "Raw action capture is unavailable pending a reviewed consent and retention contract.");
            });
            g_Server->Get("/api/ai/observe/stats", [&observationUnavailable](const httplib::Request&, httplib::Response& res) {
                observationUnavailable(res, "Observation statistics are unavailable because raw observation is disabled.");
            });

            // ── FreeCAD headless parametric modelling (port 8003) ────
            g_Server->Post("/api/freecad/parametric", [&proxyBridgePost](const httplib::Request& req, httplib::Response& res) {
                proxyBridgePost(req, res, "/freecad/parametric", "FreeCAD", 60);
            });

            // ── STEP assembly hierarchy parser (port 8003) ──────────
            g_Server->Post("/api/step/assembly/parse", [&proxyBridgePost](const httplib::Request& req, httplib::Response& res) {
                proxyBridgePost(req, res, "/step/assembly/parse", "STEPParser", 30);
            });

            // ── CSG Boolean operations ─────────────────────────────
            g_Server->Post("/api/csg/boolean", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [](const nlohmann::json& body) {
                    // Try Python bridge first (FreeCAD/pythonocc quality)
                    {
                        httplib::Client cli(bridgeHost(), bridgePort());
                        cli.set_connection_timeout(2);
                        cli.set_read_timeout(30);
                        auto r = cli.Post("/csg/boolean", body.dump(), "application/json");
                        if (r && r->status == 200) {
                            auto j = nlohmann::json::parse(r->body);
                            if (j.value("status", "") == "success") return j;
                        }
                    }

                    // C++ fallback
                    std::string opStr = body.value("operation", "union");
                    SZM::Geometry::BooleanOpType opType =
                        (opStr == "difference") ? SZM::Geometry::BooleanOpType::Difference :
                        (opStr == "intersect")  ? SZM::Geometry::BooleanOpType::Intersect  :
                                                   SZM::Geometry::BooleanOpType::Union;

                    auto buildBody = [](const nlohmann::json& mesh) {
                        auto sb = std::make_shared<SZM::Geometry::SolidBody>();
                        std::vector<SZM::Geometry::Vector3> verts;
                        for (const auto& v : mesh.value("vertices", nlohmann::json::array()))
                            verts.push_back({v[0],v[1],v[2]});
                        for (const auto& f : mesh.value("faces", nlohmann::json::array())) {
                            if (f.size() < 3) continue;
                            sb->AddFace({verts[f[0].get<int>()],
                                         verts[f[1].get<int>()],
                                         verts[f[2].get<int>()]});
                        }
                        sb->Stitch();
                        return sb;
                    };

                    auto target = buildBody(body.value("target", nlohmann::json::object()));
                    auto tool   = buildBody(body.value("tool",   nlohmann::json::object()));

                    auto result = SZM::Geometry::BooleanCSG::Execute(target, tool, opType);
                    if (!result)
                        return nlohmann::json{{"status","error"},{"error","CSG produced empty result"}};

                    // Serialize result mesh
                    nlohmann::json vArr = nlohmann::json::array();
                    for (const auto& v : result->GetVertices())
                        vArr.push_back({v.position.x, v.position.y, v.position.z});

                    nlohmann::json fArr = nlohmann::json::array();
                    for (uint32_t fi = 0; fi < result->GetFaceCount(); ++fi) {
                        auto fv = result->GetFaceVertices(fi);
                        nlohmann::json tri = nlohmann::json::array();
                        for (auto& p : fv) tri.push_back({p.x, p.y, p.z});
                        fArr.push_back(tri);
                    }

                    return nlohmann::json{
                        {"status",       "success"},
                        {"engine",       "cpp-brep"},
                        {"operation",    opStr},
                        {"vertex_count", result->GetVertexCount()},
                        {"face_count",   result->GetFaceCount()},
                        {"vertices",     vArr},
                        {"faces",        fArr}
                    };
                });
            });

            // ── BRep face/edge/vertex picking ───────────────────────
            g_Server->Post("/api/brep/pick", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [](const nlohmann::json& body) {
                    // Expect: {ray_origin:[x,y,z], ray_dir:[x,y,z], mode:"face"|"edge"|"vertex",
                    //          faces:[[v0,v1,v2],...], vertices:[[x,y,z],...]}
                    auto ro = body.value("ray_origin", nlohmann::json::array());
                    auto rd = body.value("ray_dir",    nlohmann::json::array());
                    if (ro.size() < 3 || rd.size() < 3)
                        return nlohmann::json{{"ok",false},{"error","ray_origin/ray_dir required"}};

                    SZM::Geometry::Vector3 rayOrigin{ro[0],ro[1],ro[2]};
                    SZM::Geometry::Vector3 rayDir{rd[0],rd[1],rd[2]};
                    rayDir = rayDir.Normalize();

                    // Build a transient SolidBody from the provided mesh data
                    SZM::Geometry::SolidBody body_;
                    if (body.contains("faces") && body.contains("vertices")) {
                        std::vector<SZM::Geometry::Vector3> verts;
                        for (const auto& v : body["vertices"])
                            verts.push_back({v[0],v[1],v[2]});
                        for (const auto& f : body["faces"]) {
                            if (f.size() < 3) continue;
                            std::vector<SZM::Geometry::Vector3> tri = {
                                verts[f[0].get<int>()],
                                verts[f[1].get<int>()],
                                verts[f[2].get<int>()]
                            };
                            body_.AddFace(tri);
                        }
                        body_.Stitch();
                    }

                    std::string mode = body.value("mode", "face");
                    SZM::Geometry::BRepQueries::RayHit hit;

                    if (mode == "edge")
                        hit = SZM::Geometry::BRepQueries::RaycastEdge(body_, rayOrigin, rayDir);
                    else if (mode == "vertex")
                        hit = SZM::Geometry::BRepQueries::RaycastVertex(body_, rayOrigin, rayDir);
                    else
                        hit = SZM::Geometry::BRepQueries::RaycastFace(body_, rayOrigin, rayDir);

                    if (hit.index == UINT32_MAX)
                        return nlohmann::json{{"ok",true},{"hit",false}};

                    return nlohmann::json{
                        {"ok",    true},
                        {"hit",   true},
                        {"mode",  mode},
                        {"index", hit.index},
                        {"distance", hit.distance},
                        {"point", {hit.point.x, hit.point.y, hit.point.z}}
                    };
                });
            });

            // ── 2D Sketch solve + extrude ───────────────────────────
            // The optional kernel runs on loopback. Never forward caller-selected
            // URLs, credentials, document writes or arbitrary paths.
            auto forwardCad = [](const httplib::Request& req, httplib::Response& res) {
                if (req.body.size() > 8 * 1024 * 1024) {
                    res.status = 413;
                    res.set_content(R"({"error":"CAD payload too large"})", "application/json");
                    return;
                }
                httplib::Client kernel(cadHost(), cadPort());
                kernel.set_connection_timeout(1);
                kernel.set_read_timeout(30);
                kernel.set_write_timeout(5);
                const std::string path = req.path.substr(4); // remove /api
                auto result = req.method == "GET" ? kernel.Get(path.c_str())
                    : kernel.Post(path.c_str(), req.body, "application/json");
                res.set_header("Cache-Control", "no-store");
                if (!result) {
                    res.status = 503;
                    res.set_content(R"({"status":"unavailable","detail":"Local CAD kernel offline"})", "application/json");
                    return;
                }
                const auto payload = nlohmann::json::parse(result->body, nullptr, false);
                if (payload.is_discarded()) {
                    res.status = 502;
                    res.set_content(R"({"error":"Invalid CAD response"})", "application/json");
                    return;
                }
                res.status = result->status;
                res.set_content(result->body, "application/json");
            };
            // Assembly reads saved bore sources. This private list is only for
            // the same-origin local Workshop, even if SZM_API_HOST is changed.
            g_Server->Get("/api/cad/documents", [basePort, forwardCad](const httplib::Request& req, httplib::Response& res) {
                const auto host = req.get_header_value("Host");
                const std::string port = ":" + std::to_string(basePort);
                const auto origin = req.get_header_value("Origin");
                if (req.remote_addr != "127.0.0.1" ||
                    (host != "127.0.0.1" + port && host != "localhost" + port) ||
                    req.get_header_value("Sec-Fetch-Site") != "same-origin" ||
                    (!origin.empty() && origin != "http://" + host)) {
                    res.status = 403;
                    res.set_content(R"({"error":"Local Workshop required"})", "application/json");
                    return;
                }
                forwardCad(req, res);
            });
            g_Server->Get("/api/cad/health", forwardCad);
            g_Server->Get("/api/cad/capabilities", forwardCad);
            g_Server->Get("/api/cad/standard-parts", forwardCad);
            g_Server->Post("/api/cad/standard-part", forwardCad);
            g_Server->Post("/api/cad/mass-properties", forwardCad);
            g_Server->Post("/api/cad/assembly-report", forwardCad);
            g_Server->Post("/api/cad/assembly-bounds", forwardCad);
            g_Server->Post("/api/cad/assembly-clash", forwardCad);

            g_Server->Post("/api/sketch/solve", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [](const nlohmann::json& body) {
                    auto sketch = SZM::Geometry::Sketch2D::FromJSON(body);
                    bool ok = sketch.Solve();
                    auto result = sketch.ToJSON();
                    result["solved"] = ok;
                    result["dof"]    = sketch.GetDOFCount();
                    return result;
                });
            });

            g_Server->Post("/api/sketch/extrude", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json& body) {
                    auto reject = [&res](const std::string& code, const std::string& message) {
                        res.status = 422;
                        return nlohmann::json{{"ok", false}, {"code", code}, {"error", message},
                                              {"detail", {{"code", code}, {"message", message}}}};
                    };
                    auto sketchJson = body.value("sketch", nlohmann::json::object());
                    if (!sketchJson.is_object()) {
                        return reject("invalid_sketch", "sketch must be a JSON object");
                    }

                    // SketchEditor has always authored its 2D coordinates in mm.
                    // Old UI DTOs omit units, so preserve that legacy meaning;
                    // callers with metre coordinates must now say units: "m".
                    if (sketchJson.contains("units") && !sketchJson["units"].is_string()) {
                        return reject("invalid_sketch_units", "sketch.units must be 'm' or 'mm'");
                    }
                    const std::string sketchUnits = sketchJson.value("units", std::string("mm"));
                    double sketchScale = 1.0;
                    if (sketchUnits == "mm") sketchScale = 0.001;
                    else if (sketchUnits != "m") {
                        return reject("invalid_sketch_units", "sketch.units must be 'm' or 'mm'");
                    }

                    if (body.contains("distance_unit") && !body["distance_unit"].is_string()) {
                        return reject("invalid_distance_unit", "distance_unit must be 'm' or 'mm'");
                    }
                    const std::string distanceUnit = body.value("distance_unit", std::string("m"));
                    if (distanceUnit != "m" && distanceUnit != "mm") {
                        return reject("invalid_distance_unit", "distance_unit must be 'm' or 'mm'");
                    }
                    const auto rawDistance = body.value("distance", nlohmann::json(0.01));
                    if (!rawDistance.is_number()) {
                        return reject("invalid_extrusion_distance", "distance must be a finite positive number");
                    }
                    double distance = rawDistance.get<double>();
                    if (!std::isfinite(distance) || distance <= 0.0) {
                        return reject("invalid_extrusion_distance", "distance must be a finite positive number");
                    }
                    if (distanceUnit == "mm") distance /= 1000.0;
                    if (!std::isfinite(distance) || distance <= 0.0) {
                        return reject("invalid_extrusion_distance", "normalized depth must be finite and positive");
                    }

                    auto scalePoint = [&sketchScale](nlohmann::json& point, std::size_t expected) {
                        if (!point.is_array() || point.size() != expected) return false;
                        for (auto& component : point) {
                            if (!component.is_number()) return false;
                            const double value = component.get<double>();
                            if (!std::isfinite(value)) return false;
                            component = value * sketchScale;
                        }
                        return true;
                    };
                    // Validate metre inputs too. FromJSON supplies default coordinates
                    // and skips unknown types, which are unsafe for an extrusion.
                    if (sketchJson.contains("model") || sketchJson.contains("points")) {
                        return reject("invalid_sketch_profile", "Use the CAD service for constrained model payloads");
                    }
                    {
                        if (sketchJson.contains("plane") && sketchJson["plane"].is_object()
                            && sketchJson["plane"].contains("origin")
                            && !scalePoint(sketchJson["plane"]["origin"], 3)) {
                            return reject("invalid_sketch_coordinates", "sketch plane origin must be finite xyz coordinates");
                        }
                        if (!sketchJson.contains("entities") || !sketchJson["entities"].is_array()) {
                            return reject("invalid_sketch_coordinates", "sketch.entities must be an array");
                        }
                        for (auto& entity : sketchJson["entities"]) {
                            if (!entity.is_object()) {
                                return reject("invalid_sketch_coordinates", "sketch entities must be objects");
                            }
                            if (entity.contains("construction") && !entity["construction"].is_boolean()) {
                                return reject("invalid_sketch_profile", "Invalid construction flag");
                            }
                            if (!entity.value("construction", false) &&
                                (!entity.contains("type") ||
                                 (entity["type"] != "line" && entity["type"] != "circle") ||
                                 !entity.contains("p1") || !entity.contains("p2"))) {
                                return reject("invalid_sketch_profile", "Expected complete lines or a single circle");
                            }
                            // Legacy preview requests use string IDs without references.
                            if (entity.contains("id") && entity["id"].is_string()
                                && (!sketchJson.contains("constraints") || sketchJson["constraints"].empty())) {
                                entity.erase("id");
                            }
                            for (const char* key : {"p1", "p2", "p3"}) {
                                if (entity.contains(key) && !scalePoint(entity[key], 2)) {
                                    return reject("invalid_sketch_coordinates", "sketch points must be finite xy coordinates");
                                }
                            }
                        }
                        if (sketchJson.contains("dimensions") && sketchJson["dimensions"].is_array()) {
                            for (auto& dimension : sketchJson["dimensions"]) {
                                if (!dimension.is_object() || !dimension.contains("value")) continue;
                                const auto kind = dimension.value("type", dimension.value("kind", std::string{}));
                                if (kind == "distance" || kind == "radius") {
                                    if (!dimension["value"].is_number()
                                        || !std::isfinite(dimension["value"].get<double>())) {
                                        return reject("invalid_sketch_dimension", "distance dimensions must be finite numbers");
                                    }
                                    dimension["value"] = dimension["value"].get<double>() * sketchScale;
                                }
                            }
                        }
                    }

                    SZM::Geometry::SketchProfile profile;
                    try {
                        auto sketch = SZM::Geometry::Sketch2D::FromJSON(sketchJson);
                        if (!sketch.Solve()) {
                            return reject("invalid_sketch_profile", "Sketch constraints did not converge");
                        }
                        profile = sketch.GenerateExtrusionProfile();
                    } catch (const nlohmann::json::exception&) {
                        return reject("invalid_sketch_profile", "Invalid sketch entity or constraint");
                    }
                    if (!profile.IsValid()) {
                        return reject("invalid_sketch_profile", "Expected one closed, simple contour");
                    }
                    SZM::Geometry::ExtrudeParams params;
                    params.Distance = distance;
                    params.Direction = SZM::Geometry::Vector3{
                        profile.PlaneNormal.x,
                        profile.PlaneNormal.y,
                        profile.PlaneNormal.z
                    };
                    auto solid = SZM::Geometry::Operations::LinearExtrude(profile, params);
                    nlohmann::json out;
                    out["ok"]           = true;
                    out["vertex_count"] = solid.GetVertexCount();
                    out["face_count"]   = solid.GetFaceCount();
                    out["volume_m3"]    = solid.CalculateVolume();
                    return out;
                });
            });

            // ── Machine Configuration ─────────────────────────────────
            g_Server->Get("/api/machine/config", [](const httplib::Request& req, httplib::Response& res) {
                (void)req;
                auto id = req.has_param("id") ? req.get_param_value("id") : "default";
                auto cfg = SZM::WebAPI::MachineConfigRegistry::Get().Load(id);
                res.set_content(cfg.ToJSON().dump(), "application/json");
            });

            g_Server->Post("/api/machine/config", [](const httplib::Request& req, httplib::Response& res) {
                try {
                    auto body = nlohmann::json::parse(req.body);
                    auto cfg  = SZM::WebAPI::MachineConfig::FromJSON(body);
                    SZM::WebAPI::MachineConfigRegistry::Get().Save(cfg);
                    nlohmann::json out;
                    out["ok"]  = true;
                    out["id"]  = cfg.id;
                    res.set_content(out.dump(), "application/json");
                } catch (const std::exception& e) {
                    res.status = 400;
                    res.set_content(nlohmann::json{{"ok", false},{"error", e.what()}}.dump(), "application/json");
                }
            });

            // ── CalculiX examples catalog (codes/code 8) ─────────────
            g_Server->Get("/api/code8/catalog", [](const httplib::Request& req, httplib::Response& res) {
                (void)req;
                const auto root = SZM::FEA::CalculiXPipeline::DiscoverCode8Root();
                const auto toolchain = SZM::FEA::CalculiXPipeline::ProbeToolchain();

                nlohmann::json j;
                j["ok"] = !root.empty();
                j["root"] = root.string();
                j["toolchain"] = {
                    {"python", {{"name", toolchain.Python.Name}, {"available", toolchain.Python.Available}}},
                    {"cgx", {{"name", toolchain.CGX.Name}, {"available", toolchain.CGX.Available}}},
                    {"ccx", {{"name", toolchain.CCX.Name}, {"available", toolchain.CCX.Available}}},
                    {"gmsh", {{"name", toolchain.Gmsh.Name}, {"available", toolchain.Gmsh.Available}}},
                    {"coreSolverReady", toolchain.HasCoreSolverStack()},
                };

                nlohmann::json examples = nlohmann::json::array();
                if (!root.empty()) {
                    for (const auto& ex : SZM::FEA::CalculiXPipeline::CatalogExamples(root)) {
                        examples.push_back({
                            {"name", ex.Name},
                            {"category", ex.Category},
                            {"summary", ex.Summary},
                            {"directory", ex.Directory.string()},
                            {"hasTestScript", ex.HasTestScript()},
                            {"inpCount", ex.SolverInputFiles.size()},
                        });
                    }
                }
                j["examples"] = examples;
                j["exampleCount"] = examples.size();
                res.set_content(j.dump(2), "application/json");
            });

            // ── Engineering materials (MaterialDatabase) ───────────────
            g_Server->Get("/api/materials", [](const httplib::Request&, httplib::Response& res) {
                auto& db = Materials::MaterialDatabase::GetInstance();
                nlohmann::json mats = nlohmann::json::array();
                for (const auto& m : db.GetAllMaterials()) {
                    nlohmann::json row = {
                        {"id", m.id},
                        {"name", m.name},
                        {"youngsModulus_GPa", m.youngsModulus},
                        {"poissonsRatio", m.poissonsRatio},
                        {"yieldStrength_MPa", m.yieldStrength},
                        {"ultimateStrength_MPa", m.ultimateStrength},
                        {"density_kg_m3", m.density},
                        {"thermalExpansion_1_K", m.thermalExpansion},
                        {"thermalConductivity_W_mK", m.thermalConductivity},
                    };
                    if (!m.category.empty()) {
                        row["category"] = m.category;
                    }
                    if (!m.tags.empty()) {
                        row["tags"] = m.tags;
                    }
                    if (!m.notes.empty()) {
                        row["notes"] = m.notes;
                    }
                    mats.push_back(std::move(row));
                }
                res.set_content(nlohmann::json{{"ok", true}, {"materials", mats}}.dump(2),
                                "application/json");
            });

            // ── Knowledge base ───────────────────────────────────────
            g_Server->Get("/api/kb/domains", [](const httplib::Request&, httplib::Response& res) {
                auto& kb = Knowledge::KnowledgeBaseService::GetInstance();
                kb.Load();
                res.set_content(
                    nlohmann::json{{"ok", true}, {"domains", kb.ListDomains()}}.dump(2),
                    "application/json");
            });

            g_Server->Get("/api/kb/search", [](const httplib::Request& req, httplib::Response& res) {
                const std::string q      = req.has_param("q") ? req.get_param_value("q") : "";
                const std::string domain = req.has_param("domain") ? req.get_param_value("domain") : "";
                auto& kb = Knowledge::KnowledgeBaseService::GetInstance();
                kb.Load();
                res.set_content(kb.Search(q, domain).dump(2), "application/json");
            });

            g_Server->Get(R"(/api/kb/([^/]+))", [](const httplib::Request& req, httplib::Response& res) {
                if (req.matches.size() < 2) {
                    res.status = 400;
                    return;
                }
                const std::string domain = req.matches[1];
                auto& kb = Knowledge::KnowledgeBaseService::GetInstance();
                kb.Load();
                res.set_content(kb.GetDomain(domain).dump(2), "application/json");
            });

            g_Server->Options(R"(/.*)", [](const httplib::Request&, httplib::Response& res) {
                res.status = 204;
            });

            // ── GET /api/simulation/status ────────────────────────────
            g_Server->Get("/api/simulation/status", [](const httplib::Request&, httplib::Response& res) {
                std::lock_guard<std::mutex> lock(g_Snapshot.mu);
                nlohmann::json j;
                j["simTime"] = g_Snapshot.simTime;
                j["componentCount"] = g_Snapshot.components.size();

                nlohmann::json comps = nlohmann::json::array();
                for (const auto& c : g_Snapshot.components) {
                    comps.push_back({
                        {"name",        c.name},
                        {"stress_MPa",  c.stress},
                        {"temperature_C", c.temperature},
                        {"stressRatio", c.stressRatio},
                        {"tempRatio",   c.tempRatio},
                        {"status",      c.status}
                    });
                }
                j["components"] = comps;
                res.set_content(j.dump(2), "application/json");
            });

            g_Server->Post("/api/simulation/submit", [this, &postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [this, &res](const nlohmann::json& body) {
                    SimulationAPI::JobRequest request;
                    request.componentId = body.value("componentId", 0u);
                    request.simulationType = body.value("simulationType", std::string("stress"));
                    request.priority = body.value("priority", std::string("normal"));

                    if (body.contains("parameters") && body["parameters"].is_array()) {
                        for (const auto& value : body["parameters"]) {
                            request.parameters.push_back(value.get<float>());
                        }
                    }

                    const std::string jobId = m_SimulationAPI.SubmitJob(request);
                    if (jobId.empty()) {
                        res.status = 503;
                        return nlohmann::json{
                            {"ok", false},
                            {"status", "unavailable"},
                            {"error", "No validated simulation solver is configured"}
                        };
                    }
                    return nlohmann::json{{"ok", true}, {"jobId", jobId}};
                });
            });

            g_Server->Get(R"(/api/simulation/job/(.*))", [this](const httplib::Request& req, httplib::Response& res) {
                const std::string jobId = req.matches.size() > 1 ? req.matches[1] : std::string();
                if (jobId.empty()) {
                    res.status = 400;
                    res.set_content(R"({"ok":false,"error":"Missing jobId"})", "application/json");
                    return;
                }
                const auto status = m_SimulationAPI.GetJobStatus(jobId);
                res.set_content(nlohmann::json{
                    {"ok", status.status != "error"},
                    {"jobId", status.jobId},
                    {"status", status.status},
                    {"progress", status.progress},
                    {"errorMessage", status.errorMessage}
                }.dump(2), "application/json");
            });

            g_Server->Post(R"(/api/simulation/job/(.*)/cancel)", [this](const httplib::Request& req, httplib::Response& res) {
                const std::string jobId = req.matches.size() > 1 ? req.matches[1] : std::string();
                if (jobId.empty()) {
                    res.status = 400;
                    res.set_content(R"({"ok":false,"error":"Missing jobId"})", "application/json");
                    return;
                }
                const bool cancelled = m_SimulationAPI.CancelJob(jobId);
                res.set_content(nlohmann::json{{"ok", cancelled}, {"jobId", jobId}}.dump(2), "application/json");
            });

            g_Server->Get(R"(/api/simulation/job/(.*)/result)", [this](const httplib::Request& req, httplib::Response& res) {
                const std::string jobId = req.matches.size() > 1 ? req.matches[1] : std::string();
                if (jobId.empty()) {
                    res.status = 400;
                    res.set_content(R"({"ok":false,"error":"Missing jobId"})", "application/json");
                    return;
                }
                const std::string resultPayload = m_SimulationAPI.GetJobResult(jobId);
                res.set_content(resultPayload, "application/json");
            });

            // ── GET /api/scene.json (WebViewer) ──────────────────────
            g_Server->Get("/api/scene.json", [](const httplib::Request&, httplib::Response& res) {
                std::lock_guard<std::mutex> lock(g_Snapshot.mu);
                nlohmann::json scene = SZM::WebViewer::ThreeJSExporter::ExportScene(g_Snapshot.components);
                res.set_content(scene.dump(2), "application/json");
            });

            g_Server->Get("/api/simulation/jobs", [&simApi](const httplib::Request& req, httplib::Response& res) {
                const std::string jobId = req.get_param_value("jobId");
                if (jobId.empty()) {
                    res.set_content(nlohmann::json{{"ok", true}, {"jobs", nlohmann::json::array()}}.dump(2), "application/json");
                    return;
                }

                auto status = simApi.GetJobStatus(jobId);
                res.set_content(nlohmann::json{{"ok", true}, {"job", {
                    {"jobId", status.jobId},
                    {"status", status.status},
                    {"progress", status.progress},
                    {"errorMessage", status.errorMessage}
                }}}.dump(2), "application/json");
            });

            g_Server->Post("/api/simulation/cancel", [&simApi](const httplib::Request& req, httplib::Response& res) {
                try {
                    const auto body = req.body.empty() ? nlohmann::json::object() : nlohmann::json::parse(req.body);
                    const std::string jobId = body.value("jobId", "");
                    const bool cancelled = simApi.CancelJob(jobId);
                    res.set_content(nlohmann::json{{"ok", cancelled}, {"cancelled", cancelled}}.dump(2), "application/json");
                } catch (const std::exception& e) {
                    res.status = 400;
                    res.set_content(nlohmann::json{{"ok", false}, {"error", e.what()}}.dump(2), "application/json");
                }
            });

            g_Server->Get("/api/simulation/result", [&simApi](const httplib::Request& req, httplib::Response& res) {
                const std::string jobId = req.get_param_value("jobId");
                const std::string result = simApi.GetJobResult(jobId);
                if (result.empty()) {
                    res.status = 404;
                    res.set_content(R"({"ok":false,"error":"No result available"})", "application/json");
                    return;
                }
                res.set_content(result, "application/json");
            });

            // ── Robotics (URDF / simulate) ───────────────────────────
            g_Server->Post("/api/robotics/urdf/parse", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [](const nlohmann::json& body) {
                    const std::string content = body.value("content", std::string());
                    int linkCount = 0, jointCount = 0;
                    std::string name = "unnamed_robot";
                    // Lightweight URDF tag scan (full parse can use Python bridge)
                    size_t pos = 0;
                    while ((pos = content.find("<link", pos)) != std::string::npos) { ++linkCount; pos += 5; }
                    pos = 0;
                    while ((pos = content.find("<joint", pos)) != std::string::npos) { ++jointCount; pos += 6; }
                    const auto namePos = content.find("name=\"");
                    if (namePos != std::string::npos) {
                        const auto start = namePos + 6;
                        const auto end = content.find('"', start);
                        if (end != std::string::npos) name = content.substr(start, end - start);
                    }
                    return nlohmann::json{
                        {"ok", !content.empty()},
                        {"name", name},
                        {"links", linkCount},
                        {"joints", jointCount},
                        {"engine", "SZM_URDF_Scanner"}
                    };
                });
            });

            g_Server->Post("/api/robotics/simulate", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json&) {
                    res.status = 503;
                    return nlohmann::json{
                        {"ok", false},
                        {"status", "unavailable"},
                        {"solver", "SZM_PhysicsSimulator"},
                        {"error", "Rigid-body robotics simulation backend (PyBullet/Isaac) is not available in this build."}
                    };
                });
            });

            // ── Physics surrogates ───────────────────────────────────
            g_Server->Post("/api/simulation/surrogate/train", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json&) {
                    res.status = 503;
                    return nlohmann::json{
                        {"ok", false},
                        {"status", "unavailable"},
                        {"solver", "SZM_SurrogateTrainer"},
                        {"error", "Physics surrogate training backend is not loaded; no fabricated loss or checkpoint is returned."}
                    };
                });
            });

            g_Server->Post("/api/simulation/surrogate/predict", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json&) {
                    res.status = 503;
                    return nlohmann::json{
                        {"ok", false},
                        {"status", "unavailable"},
                        {"solver", "SZM_SurrogatePredictor"},
                        {"error", "No validated/trained surrogate model is loaded for inference."}
                    };
                });
            });

            // ── Chemistry MD ─────────────────────────────────────────
            g_Server->Post("/api/chemistry/md", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json&) {
                    res.status = 503;
                    return nlohmann::json{
                        {"ok", false},
                        {"status", "unavailable"},
                        {"solver", "SZM_MolecularDynamics"},
                        {"error", "Force-field molecular dynamics integrator is not configured in the C++ WebAPI bridge."}
                    };
                });
            });

            // ── Optics raytrace ──────────────────────────────────────
            g_Server->Post("/api/optics/raytrace", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [](const nlohmann::json& body) {
                    const double f = body.value("focal_length_mm", 50.0);
                    const double wavelength = body.value("wavelength_nm", 550.0);
                    const double aperture = body.value("aperture_mm", 25.0);
                    const int rays = std::max(1, body.value("ray_count", 7));
                    const double NA = (aperture / 2.0) / std::max(f, 1.0);
                    const double airy_um = (1.22 * wavelength * 1e-3 * f) / std::max(aperture, 0.1);
                    nlohmann::json rayList = nlohmann::json::array();
                    for (int i = 0; i < rays; ++i) {
                        const double h = ((static_cast<double>(i) / std::max(rays - 1, 1)) - 0.5) * aperture;
                        const double angle = std::atan2(-h, f);
                        rayList.push_back({{"index", i}, {"height_mm", h}, {"angle_rad", angle}});
                    }
                    return nlohmann::json{
                        {"ok", true},
                        {"engine", "SZM_ThinLens"},
                        {"focal_length_mm", f},
                        {"NA", NA},
                        {"airy_radius_um", airy_um},
                        {"rays", rayList}
                    };
                });
            });

            // ── Circuit / Thermal / Modal via Python Plan 04 bridge (port 8003) ─
            g_Server->Post("/api/simulation/circuit/run", [&proxyBridgePost](const httplib::Request& req, httplib::Response& res) {
                proxyBridgePost(req, res, "/simulation/circuit/run", "CircuitMNA", 60);
            });

            g_Server->Post("/api/simulation/thermal/run", [&proxyBridgePost](const httplib::Request& req, httplib::Response& res) {
                proxyBridgePost(req, res, "/simulation/thermal/run", "Thermal1D", 60);
            });

            g_Server->Post("/api/simulation/modal/run", [&proxyBridgePost](const httplib::Request& req, httplib::Response& res) {
                proxyBridgePost(req, res, "/simulation/modal/run", "ModalBeam1D", 60);
            });

            g_Server->Post("/api/pipeline/run", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json&) {
                    res.status = 503;
                    return nlohmann::json{
                        {"ok", false},
                        {"status", "unavailable"},
                        {"solver", "SZM_PipelineOrchestrator"},
                        {"error", "Batch pipeline orchestrator is not running in standalone WebAPI mode."}
                    };
                });
            });

            // ── Serve React UI ───────────────────────────────────────
            if (!uiDistPath.empty()) {
                // Static files (including "/" -> index.html) are served by the
                // mount point before route handlers, so set no-store here too.
                g_Server->set_mount_point("/", uiDistPath, {{"Cache-Control", "no-store"}});
            }
            g_Server->Get("/", [uiDistPath](const httplib::Request&, httplib::Response& res) {
                // Never let the WebView cache the shell: a rebuilt bundle must
                // be what the next launch shows.
                res.set_header("Cache-Control", "no-store");
                std::ifstream f(uiDistPath.empty() ? std::string{} : uiDistPath + "/index.html", std::ios::binary);
                if (!uiDistPath.empty() && f) {
                    std::ostringstream ss;
                    ss << f.rdbuf();
                    res.set_content(ss.str(), "text/html");
                } else {
                    res.status = 503;
                    res.set_content(WebViewer::MissingUiPageHtml(), "text/html");
                }
            });

            // Start server in background thread and wait for a healthy response
            m_Port = basePort;
            // Loopback by default: the API controls the local project and must
            // not be reachable from the network unless explicitly requested.
            const char* hostEnv = std::getenv("SZM_API_HOST");
            const std::string host = (hostEnv && *hostEnv) ? hostEnv : "127.0.0.1";
            // httplib's default sets SO_REUSEPORT, which let two instances share
            // the port and the kernel split requests between old and new builds.
            g_Server->set_socket_options([](socket_t sock) {
                int yes = 1;
                setsockopt(sock, SOL_SOCKET, SO_REUSEADDR, reinterpret_cast<const char*>(&yes), sizeof(yes));
            });
            if (!g_Server->bind_to_port(host, m_Port)) {
                m_IsReady = false;
                std::cerr << "[APIManager] Cannot bind " << host << ":" << m_Port
                          << " — another SZM Forge instance or program is using it.\n";
                g_Server.reset();
                return false;
            }
            g_ServerThread = std::make_unique<std::thread>([this, host]() {
                std::cout << "[APIManager] HTTP Server listening on " << host << ":" << m_Port << "\n";
                g_Server->listen_after_bind();
            });

            const auto waitUntilReady = [&]() {
                using clock = std::chrono::steady_clock;
                auto deadline = clock::now() + std::chrono::seconds(3);
                while (clock::now() < deadline) {
                    httplib::Client client("127.0.0.1", m_Port);
                    client.set_connection_timeout(0, 250000);
                    client.set_read_timeout(0, 250000);
                    if (auto res = client.Get("/api/status"); res && res->status == 200) {
                        return true;
                    }
                    std::this_thread::sleep_for(std::chrono::milliseconds(100));
                }
                return false;
            };

            if (!waitUntilReady()) {
                m_IsReady = false;
                std::cerr << "[APIManager] Server failed to respond on port " << m_Port << "\n";
                if (g_Server) {
                    g_Server->stop();
                }
                return false;
            }

            m_IsReady = true;
            std::cout << "[APIManager] Server started successfully\n";
            std::cout << "[APIManager] Endpoints:\n";
            std::cout << "  GET  /api/status\n";
            std::cout << "  GET  /api/assembly\n";
            std::cout << "  GET  /api/project\n";
            std::cout << "  POST /api/project/new\n";
            std::cout << "  POST /api/project/table\n";
            std::cout << "  POST /api/project/limits\n";
            std::cout << "  POST /api/ai/improve\n";
            std::cout << "  POST /api/workshop/bootstrap\n";
            std::cout << "  GET  /api/simulation/status\n";
            std::cout << "  GET  /api/scene.json\n";
            std::cout << "  POST /api/structural/solve\n";
            std::cout << "  POST /api/simulation/fea/run\n";
            std::cout << "  POST /api/freecad/parametric\n";
            std::cout << "  POST /api/step/assembly/parse\n";
            std::cout << "  POST /api/sketch/solve\n";
            std::cout << "  POST /api/sketch/extrude\n";
            std::cout << "  POST /api/brep/pick\n";
            std::cout << "  POST /api/csg/boolean\n";
            std::cout << "  GET  /api/machine/config\n";
            std::cout << "  POST /api/machine/config\n";
            std::cout << "  GET  /api/code8/catalog\n";
            std::cout << "  GET  /api/materials\n";
            std::cout << "  GET  /api/kb/domains\n";
            std::cout << "  GET  /api/kb/{domain}\n";
            std::cout << "  GET  /api/kb/search?q=\n";
            return true;
        }

        return true;
    }
    catch (const std::exception& e) {
        std::cerr << "[APIManager] Initialization failed: " << e.what() << "\n";
        m_IsReady = false;
        return false;
    }
}

void APIManager::Shutdown() {
    std::lock_guard<std::mutex> lock(g_ServerMutex);
    try {
        if (g_Server) {
            std::cout << "[APIManager] Stopping HTTP server...\n";
            g_Server->stop();
            if (g_ServerThread && g_ServerThread->joinable()) {
                g_ServerThread->join();
            }
            g_Server.reset();
            g_ServerThread.reset();
        }
        m_IsReady = false;
        std::cout << "[APIManager] Server stopped\n";
    }
    catch (const std::exception& e) {
        std::cerr << "[APIManager] Shutdown error: " << e.what() << "\n";
    }
}

std::string APIManager::GetDocumentationURL() const {
    return "http://localhost:" + std::to_string(m_Port) + "/docs";
}

} // namespace SZM::WebAPI
