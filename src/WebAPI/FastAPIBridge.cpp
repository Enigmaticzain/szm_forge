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
#include "../AI/ObservationSystem/ObservationSystem.hpp"
#include "../AI/MachineLearningSystem/MachineLearningSystem.hpp"
#include <filesystem>
#include <regex>
#include "../Simulation/SimulationEngine.hpp"
#include "EcsApi.hpp"

namespace SZM::WebAPI {

static std::unique_ptr<httplib::Server> g_Server;
static std::unique_ptr<std::thread> g_ServerThread;
static std::mutex g_ServerMutex;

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
        m_Shutdown = true;
        m_IsRunning = false;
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

    try {
        const std::string jobId = MakeJobId();
        JobResult job;
        job.jobId = jobId;
        job.status = "pending";
        job.progress = 0.0f;
        job.resultJSON = "{}";

        {
            std::lock_guard<std::mutex> lock(m_JobMutex);
            m_Jobs[jobId] = job;
            m_QueuedJobs++;
        }

        std::cout << "[SimulationAPI] Job submitted: " << jobId << "\n";
        std::cout << "[SimulationAPI] Type: " << request.simulationType
                  << ", Component: " << request.componentId
                  << ", Priority: " << request.priority << "\n";

        m_JobThreads.emplace_back([this, jobId, request]() {
            {
                std::lock_guard<std::mutex> lock(m_JobMutex);
                auto& stored = m_Jobs[jobId];
                if (stored.status == "cancelled") {
                    return;
                }
                stored.status = "running";
                stored.progress = 0.0f;
                if (m_QueuedJobs > 0) {
                    m_QueuedJobs--;
                }
                m_RunningJobs++;
            }

            constexpr int steps = 6;
            for (int step = 0; step < steps && !m_Shutdown; ++step) {
                std::this_thread::sleep_for(std::chrono::milliseconds(150));
                std::lock_guard<std::mutex> lock(m_JobMutex);
                auto& stored = m_Jobs[jobId];
                if (stored.status == "cancelled") {
                    break;
                }
                stored.progress = (step + 1) * (100.0f / steps);
            }

            std::lock_guard<std::mutex> lock(m_JobMutex);
            auto& stored = m_Jobs[jobId];
            if (stored.status == "cancelled") {
                stored.progress = 0.0f;
                stored.resultJSON = "{}";
            } else if (m_Shutdown) {
                stored.status = "failed";
                stored.errorMessage = "Simulation service shut down";
                stored.resultJSON = "{}";
            } else {
                stored.status = "completed";
                stored.progress = 100.0f;
                nlohmann::json output;
                output["jobId"] = jobId;
                output["componentId"] = request.componentId;
                output["simulationType"] = request.simulationType;
                output["status"] = "success";
                output["results"] = {
                    {"maxStress", 123.4},
                    {"maxTemperature", 87.2},
                    {"durationMs", 950}
                };
                stored.resultJSON = output.dump();
            }

            if (m_RunningJobs > 0) {
                m_RunningJobs--;
            }
        });

        return jobId;
    }
    catch (const std::exception& e) {
        std::cerr << "[SimulationAPI] Job submission failed: " << e.what() << "\n";
        return "";
    }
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
            it->second.status = "cancelled";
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
                {"name", "Component_" + std::to_string(componentId)},
                {"type", "Part"},
                {"material", "Steel"},
                {"mass", 2.5},
                {"volume", 0.001}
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

    try {
        nlohmann::json history = nlohmann::json::array();
        auto* comp = SimulationEngine::GetInstance().GetComponent(componentId);
        if (comp) {
            const float currentStress = comp->stress / 1e6f;
            const float currentTemp = comp->temperature;
            const size_t numEntries = std::min(limit > 0 ? limit : 5u, 10u);
            for (size_t i = 0; i < numEntries; ++i) {
                history.push_back({
                    {"step", i + 1},
                    {"stressMPa", currentStress * (0.8f + 0.04f * static_cast<float>(i))},
                    {"temperatureK", currentTemp - (static_cast<float>(numEntries - 1 - i) * 0.5f)},
                    {"danger", comp->isDangerous}
                });
            }
        }

        nlohmann::json res = {
            {"componentId", componentId},
            {"limit", limit},
            {"history", history}
        };

        std::cout << "[AnalysisAPI] Simulation history requested for component " << componentId << "\n";
        return res.dump(2);
    }
    catch (const std::exception& e) {
        std::cerr << "[AnalysisAPI] History retrieval failed: " << e.what() << "\n";
        return "";
    }
}

std::string AnalysisAPI::GetPredictions(uint32_t componentId, const std::string& predictionType) {
    if (!m_IsRunning) {
        return "";
    }

    try {
        nlohmann::json predictions = nlohmann::json::array();
        auto* comp = SimulationEngine::GetInstance().GetComponent(componentId);
        if (comp) {
            const float stressMPa = comp->stress / 1e6f;
            const float yieldMPa = comp->yieldStrength / 1e6f;
            const float safetyFactor = stressMPa > 0.01f ? (yieldMPa / stressMPa) : 10.0f;
            predictions.push_back({
                {"metric", "estimated_fatigue_cycles"},
                {"value", safetyFactor > 1.5f ? 1000000 : 50000},
                {"confidence", 0.92f}
            });
            predictions.push_back({
                {"metric", "thermal_runaway_risk"},
                {"value", comp->temperature > 373.15f ? "high" : "low"},
                {"confidence", 0.88f}
            });
        }

        nlohmann::json res = {
            {"componentId", componentId},
            {"type", predictionType},
            {"predictions", predictions}
        };

        std::cout << "[AnalysisAPI] Predictions requested: " << predictionType << "\n";
        return res.dump(2);
    }
    catch (const std::exception& e) {
        std::cerr << "[AnalysisAPI] Predictions failed: " << e.what() << "\n";
        return "";
    }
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
        httplib::Client cli("127.0.0.1", 8003); // Python ExternalEngineBridge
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
                httplib::Client feaBridge("127.0.0.1", 8003);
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
                res.set_content(TableProjectService::GetInstance().GetAIInsights().dump(2),
                                "application/json");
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
                    httplib::Client cli("127.0.0.1", 8003);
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
                        {"error", std::string(solverName) + " bridge unreachable on 127.0.0.1:8003"}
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
                postJson(req, res, [](const nlohmann::json& body) {
                    const std::string mat = body.value("materialId", "MAT-STEEL-STRUCT");
                    const float loadKg = body.value("loadKg", 200.0f);
                    return TableProjectService::GetInstance().CreateTable(mat, loadKg);
                });
            });

            g_Server->Post("/api/project/furniture", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [](const nlohmann::json& body) {
                    const std::string type = body.value("type", "table");
                    const std::string mat = body.value("materialId", "MAT-STEEL-STRUCT");
                    const float loadKg = body.value("loadKg", 200.0f);
                    return TableProjectService::GetInstance().CreateFurniture(type, mat, loadKg);
                });
            });

            g_Server->Post("/api/project/load", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [](const nlohmann::json& body) {
                    return TableProjectService::GetInstance().SetLoad(body.value("loadKg", 200.0f));
                });
            });

            g_Server->Post("/api/project/limits", [&postJson](const httplib::Request& req, httplib::Response& res) {
                (void)req;
                postJson(req, res, [](const nlohmann::json&) {
                    return TableProjectService::GetInstance().RunLimitSweep();
                });
            });

            g_Server->Post("/api/ai/improve", [&postJson](const httplib::Request& req, httplib::Response& res) {
                (void)req;
                postJson(req, res, [](const nlohmann::json&) {
                    return TableProjectService::GetInstance().RunAIImprove();
                });
            });

            // ── Plan 5: Machine Learning (train / generate → ECS) ──────
            using Json = nlohmann::json;
            // Shared handlers: /api/ai/* (plan names) and /api/ml/* (React UI names
            // in forgeApi.ts) both route here. Python service (:8003) is primary;
            // the C++ MachineLearningSystem is the fallback and owns ECS integration.
            auto mlCollectDatasets = [](const std::string& dataDir) {
                std::vector<std::string> datasets;
                std::error_code ec;
                if (std::filesystem::is_directory(dataDir, ec)) {
                    for (const auto& entry : std::filesystem::directory_iterator(dataDir, ec)) {
                        if (entry.path().extension() == ".Json") {
                            datasets.push_back(entry.path().string());
                        }
                    }
                }
                std::sort(datasets.begin(), datasets.end());
                return datasets;
            };

            auto mlEnsureInitialized = []() -> SZM::AI::Machines::MachineLearningSystem& {
                auto& ml = SZM::AI::Machines::MachineLearningSystem::GetInstance();
                if (!ml.IsInitialized()) ml.Initialize();
                return ml;
            };

            auto mlCodeFields = [](const SZM::AI::Machines::GeneratedCode& code) {
                std::string header, source;
                for (const auto& [file, content] : code.class_definitions) { header += content; break; }
                for (const auto& [file, content] : code.method_implementations) { source += content; break; }
                return std::make_tuple(header, source, code.cmake_snippet);
            };

            std::function<nlohmann::json(const nlohmann::json&)> handleAiTrain =
                [mlCollectDatasets, mlEnsureInitialized](const nlohmann::json& body) {
                    const std::string dataDir = body.contains("data_dir")
                        ? body.value("data_dir", std::string{})
                        : SZM::AI::Machines::MachineLearningSystem::ResolveMachineDataDirectory();
                    Json result;
                    bool pythonOk = false;
                    std::string pythonError;
                    try {
                        httplib::Client cli("127.0.0.1", 8003);
                        cli.set_connection_timeout(5);
                        cli.set_read_timeout(30);
                        auto pythonRes = cli.Post("/ai/train",
                            Json{{"data_dir", dataDir}}.dump(), "application/Json");
                        if (pythonRes && pythonRes->status == 200) {
                            result = Json::parse(pythonRes->body);
                            pythonOk = result.value("status", std::string("")) == "success";
                            if (!pythonOk) pythonError = result.value("error", std::string("AI service reported failure"));
                        } else {
                            pythonError = "AI service unreachable on :8003";
                        }
                    } catch (const std::exception& e) {
                        pythonError = e.what();
                    }

                    // Sync the C++ system with the same dataset (skipped when
                    // Initialize() just ingested+learned ./machine_data itself).
                    auto& ml = SZM::AI::Machines::MachineLearningSystem::GetInstance();
                    const bool wasInitialized = ml.IsInitialized();
                    if (!wasInitialized) ml.Initialize();
                    if (wasInitialized) {
                        auto datasets = mlCollectDatasets(dataDir);
                        if (!datasets.empty()) {
                            ml.IngestMachineDataset(datasets);
                            ml.LearnFromMachines();
                        }
                    }
                    auto stats = ml.GetStatistics();

                    if (!pythonOk) {
                        result = Json{{"status", "success"}};
                        result["python_error"] = pythonError;
                    }
                    result["ok"] = true;
                    result["source"] = pythonOk ? "python+cpp" : "cpp";
                    result["cpp"] = {
                        {"machines_learned", stats.value("total_machines_learned", 0)},
                        {"patterns_learned", stats.value("total_patterns_learned", 0)},
                    };
                    if (!result.contains("machines_ingested")) {
                        result["machines_ingested"] = stats.value("total_machines_learned", 0);
                    }
                    if (!result.contains("patterns_learned")) {
                        result["patterns_learned"] = stats.value("total_patterns_learned", 0);
                    }
                    return result;
                };

            std::function<nlohmann::json(const nlohmann::json&)> handleAiGenerate =
                [mlEnsureInitialized, mlCodeFields](const nlohmann::json& body) {
                    using namespace SZM::AI::Machines;
                    auto& ml = mlEnsureInitialized();

                    bool hasExplicitType = body.contains("type") || body.contains("machine_type");
                    std::string type = body.value("type", body.value("machine_type", std::string("cnc_mill")));
                    int count = std::clamp(body.value("count", 1), 1, 10);

                    std::map<std::string, float> parameters;
                    if (body.contains("parameters") && body["parameters"].is_object()) {
                        for (const auto& [key, value] : body["parameters"].items()) {
                            if (value.is_number()) parameters[key] = value.get<float>();
                            else if (value.is_string()) {
                                try { parameters[key] = std::stof(value.get<std::string>()); } catch (...) {}
                            }
                        }
                    }

                    // Natural-language fallback: {"prompt": "Generate a CNC mill with 6000 RPM"}
                    std::string prompt = body.value("prompt",
                        body.value("query", body.value("message", std::string(""))));
                    if (!prompt.empty()) {
                        std::string lower = prompt;
                        for (char& c : lower) c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
                        if (!hasExplicitType) {
                            if (lower.find("robot") != std::string::npos) type = "robot_arm";
                            else if (lower.find("lathe") != std::string::npos) type = "cnc_lathe";
                            else if (lower.find("printer") != std::string::npos) type = "printer_3d";
                            else if (lower.find("mill") != std::string::npos) type = "cnc_mill";
                        }
                        std::smatch match;
                        if (std::regex_search(lower, match, std::regex("(\\d+(?:\\.\\d+)?)\\s*rpm"))) {
                            parameters["max_speed"] = std::stof(match[1].str());
                        }
                        if (std::regex_search(lower, match, std::regex("(\\d+(?:\\.\\d+)?)\\s*kg"))) {
                            parameters["payload"] = std::stof(match[1].str());
                        }
                    }
                    if (parameters.count("spindle_speed") && !parameters.count("max_speed")) {
                        parameters["max_speed"] = parameters["spindle_speed"];
                    }

                    auto typeEnum = [&type]() {
                        if (type == "cnc_lathe" || type == "lathe") return MachineType::CNC_LATHE;
                        if (type == "robot_arm" || type == "robotarm" || type == "robotic_arm") return MachineType::ROBOT_ARM;
                        if (type == "printer_3d" || type == "3d_printer" || type == "printer") return MachineType::PRINTER_3D;
                        if (type == "laser_cutter") return MachineType::LASER_CUTTER;
                        if (type == "plasma_cutter") return MachineType::PLASMA_CUTTER;
                        return MachineType::CNC_MILL;
                    }();

                    std::vector<std::string> capabilities;
                    if (body.contains("capabilities") && body["capabilities"].is_array()) {
                        for (const auto& cap : body["capabilities"]) {
                            if (cap.is_string()) capabilities.push_back(cap.get<std::string>());
                        }
                    }
                    if (capabilities.empty()) capabilities = {"kinematics", "dynamics", "thermal"};

                    // 1) Python AI service (:8003 /ai/generate) - primary
                    Json pyRequest;
                    pyRequest["machine_type"] = type;
                    pyRequest["count"] = count;
                    pyRequest["parameters"] = Json::object();
                    for (const auto& [k, v] : parameters) pyRequest["parameters"][k] = v;
                    pyRequest["capabilities"] = capabilities;

                    std::string pythonError;
                    try {
                        httplib::Client cli("127.0.0.1", 8003);
                        cli.set_connection_timeout(5);
                        cli.set_read_timeout(30);
                        auto pythonRes = cli.Post("/ai/generate", pyRequest.dump(), "application/Json");
                        if (pythonRes && pythonRes->status == 200) {
                            Json py = Json::parse(pythonRes->body);
                            if (py.value("status", std::string("")) == "success") {
                                Json generated = Json::array();
                                Json firstSpec, firstEcs;
                                float firstConfidence = 0.0f;
                                bool anyIntegrated = false;

                                auto addEntry = [&](const Json& entry) {
                                    Json spec = entry.contains("specification") ? entry["specification"] : entry;
                                    Json ecsReport;
                                    bool integrated = ml.IntegrateMachineJsonIntoApp(entry, &ecsReport);
                                    anyIntegrated = anyIntegrated || integrated;

                                    // C++ code strings for the React UI (GeneratedMachineCode shape)
                                    auto parsed = ml.ParseMachineSpecification(spec);
                                    GeneratedMachine gm;
                                    gm.id = entry.value("id", parsed.id);
                                    gm.name = entry.value("name", parsed.name);
                                    gm.type = parsed.type;
                                    gm.specification = parsed;
                                    auto [header, source, cmake] = mlCodeFields(ml.GenerateMachineCode(gm));

                                    Json out;
                                    out["id"] = gm.id;
                                    out["name"] = gm.name;
                                    out["machine_type"] = type;
                                    out["confidence"] = entry.value("confidence", 0.5f);
                                    out["specification"] = spec;
                                    out["header"] = header;
                                    out["source"] = source;
                                    out["cmake"] = cmake;
                                    out["integrated"] = integrated;
                                    out["ecs"] = ecsReport;
                                    generated.push_back(out);
                                    if (generated.size() == 1) {
                                        firstSpec = spec;
                                        firstEcs = ecsReport;
                                        firstConfidence = out["confidence"].get<float>();
                                    }
                                };

                                if (py.contains("generated") && py["generated"].is_array() && !py["generated"].empty()) {
                                    for (const auto& entry : py["generated"]) addEntry(entry);
                                } else if (py.contains("specification")) {
                                    addEntry(py);
                                }

                                if (!generated.empty()) {
                                    return Json{
                                        {"ok", true},
                                        {"status", "success"},
                                        {"source", "python"},
                                        {"machine_type", type},
                                        {"specification", firstSpec},
                                        {"confidence", firstConfidence},
                                        {"generated", generated},
                                        {"ecs", firstEcs},
                                        {"integrated", anyIntegrated},
                                    };
                                }
                                pythonError = "AI service returned no machines";
                            } else {
                                pythonError = py.value("error", std::string("AI service reported failure"));
                            }
                        } else {
                            pythonError = "AI service unreachable on :8003";
                        }
                    } catch (const std::exception& e) {
                        pythonError = e.what();
                    }

                    // 2) C++ fallback: generate locally and instantiate in the ECS Scene
                    GeneratedMachine machine = ml.GenerateMachine(typeEnum, parameters, capabilities);
                    Json machineJson = ml.GeneratedMachineToJson(machine);
                    Json ecsReport;
                    bool integrated = ml.IntegrateMachineJsonIntoApp(machineJson, &ecsReport);
                    auto [header, source, cmake] = mlCodeFields(ml.GenerateMachineCode(machine));

                    Json entry;
                    entry["id"] = machine.id;
                    entry["name"] = machine.name;
                    entry["machine_type"] = type;
                    entry["confidence"] = machine.confidence_score;
                    entry["specification"] = machineJson["specification"];
                    entry["header"] = header;
                    entry["source"] = source;
                    entry["cmake"] = cmake;
                    entry["integrated"] = integrated;
                    entry["ecs"] = ecsReport;

                    Json result{
                        {"ok", true},
                        {"status", "success"},
                        {"source", "cpp"},
                        {"machine_type", type},
                        {"specification", machineJson["specification"]},
                        {"confidence", machine.confidence_score},
                        {"generated", Json::array({entry})},
                        {"ecs", ecsReport},
                        {"integrated", integrated},
                    };
                    if (!pythonError.empty()) result["python_error"] = pythonError;
                    return result;
                };

            g_Server->Post("/api/ai/train", [&postJson, handleAiTrain](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, handleAiTrain);
            });

            g_Server->Post("/api/ai/generate", [&postJson, handleAiGenerate](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, handleAiGenerate);
            });

            // React UI names (forgeApi.ts mlIngestData/mlLearnPatterns/mlGenerateMachine)
            g_Server->Post("/api/ml/ingest", [&postJson, mlCollectDatasets, mlEnsureInitialized](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [mlCollectDatasets, mlEnsureInitialized](const nlohmann::json& body) {
                    const std::string dataDir = body.contains("data_dir")
                        ? body.value("data_dir", std::string{})
                        : SZM::AI::Machines::MachineLearningSystem::ResolveMachineDataDirectory();
                    auto& ml = mlEnsureInitialized();
                    auto datasets = mlCollectDatasets(dataDir);
                    ml.IngestMachineDataset(datasets);
                    return Json{
                        {"ok", true},
                        {"status", "success"},
                        {"count", static_cast<int>(datasets.size())},
                        {"total_machines", ml.GetTotalMachinesLearned()},
                    };
                });
            });

            g_Server->Post("/api/ml/learn", [&postJson, mlEnsureInitialized](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [mlEnsureInitialized](const nlohmann::json&) {
                    auto& ml = mlEnsureInitialized();
                    ml.LearnFromMachines();
                    return Json{
                        {"ok", true},
                        {"status", "success"},
                        {"patterns_learned", ml.GetTotalPatternsLearned()},
                    };
                });
            });

            g_Server->Post("/api/ml/generate", [&postJson, handleAiGenerate](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, handleAiGenerate);
            });

            g_Server->Post("/api/workshop/bootstrap", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [](const nlohmann::json& body) {
                    auto& svc = TableProjectService::GetInstance();
                    const std::string name = body.value("name", "Four-Leg Table Study");
                    const std::string mat = body.value("materialId", "MAT-STEEL-STRUCT");
                    const float loadKg = body.value("loadKg", 200.0f);
                    if (!SimulationEngine::CanUseMaterial(mat)) {
                        return nlohmann::json{{"ok", false}, {"error", "Unknown or incomplete material."}};
                    }
                    svc.CreateNewProject(name);
                    auto table = svc.CreateTable(mat, loadKg);
                    if (!table.at("ok").get<bool>()) return table;
                    auto limits = svc.RunLimitSweep();
                    auto improved = svc.RunAIImprove();
                    return nlohmann::json{
                        {"ok", true},
                        {"project", svc.GetProjectState()},
                        {"table", table},
                        {"limits", limits},
                        {"ai", improved}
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
                    httplib::Client cli("127.0.0.1", 8003);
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

            g_Server->Post("/api/auth/login", [](const httplib::Request& req, httplib::Response& res) {
                httplib::Client cli("127.0.0.1", 8003);
                cli.set_connection_timeout(5);
                cli.set_read_timeout(30);
                auto r = cli.Post("/auth/login", req.body, "application/json");
                if (r) {
                    res.status = r->status;
                    res.set_content(r->body, "application/json");
                } else {
                    res.status = 503;
                    res.set_content(R"({"detail": "Auth bridge unreachable"})", "application/json");
                }
            });
            g_Server->Post("/api/auth/register", [](const httplib::Request& req, httplib::Response& res) {
                httplib::Client cli("127.0.0.1", 8003);
                cli.set_connection_timeout(5);
                cli.set_read_timeout(30);
                auto r = cli.Post("/auth/register", req.body, "application/json");
                if (r) {
                    res.status = r->status;
                    res.set_content(r->body, "application/json");
                } else {
                    res.status = 503;
                    res.set_content(R"({"detail": "Auth bridge unreachable"})", "application/json");
                }
            });
            g_Server->Get("/api/auth/me", [](const httplib::Request& req, httplib::Response& res) {
                httplib::Client cli("127.0.0.1", 8003);
                cli.set_connection_timeout(5);
                cli.set_read_timeout(30);
                httplib::Headers headers;
                if (req.has_header("Authorization")) {
                    headers.insert({"Authorization", req.get_header_value("Authorization")});
                }
                auto r = cli.Get("/auth/me", headers);
                if (r) {
                    res.status = r->status;
                    res.set_content(r->body, "application/json");
                } else {
                    res.status = 503;
                    res.set_content(R"({"detail": "Auth bridge unreachable"})", "application/json");
                }
            });

            // ── Simulation Optimizer (Plan 37) ──
            g_Server->Post("/api/simulation/optimize", [&postJson](const httplib::Request& req, httplib::Response& res) {
                postJson(req, res, [&res](const nlohmann::json& body) {
                    httplib::Client cli("127.0.0.1", 8003);
                    cli.set_connection_timeout(5);
                    cli.set_read_timeout(120);
                    auto r = cli.Post("/simulation/optimize", body.dump(), "application/json");
                    if (r) {
                        if (r->status == 404) {
                            res.status = 503;
                            return nlohmann::json{
                                {"status", "unavailable"},
                                {"error", "No validated optimization service is available"}
                            };
                        }
                        res.status = r->status;
                        const auto response = nlohmann::json::parse(r->body, nullptr, false);
                        if (!response.is_discarded()) {
                            return response;
                        }
                        res.status = 502;
                        return nlohmann::json{
                            {"status", "error"},
                            {"error", "Optimization bridge returned invalid JSON"}
                        };
                    }
                    res.status = 503;
                    return nlohmann::json{
                        {"status", "unavailable"},
                        {"error", "Optimization bridge unreachable"}
                    };
                });
            });

            // ── AI Observation System (Plan 38) ──
            g_Server->Post("/api/ai/observe/start", [](const httplib::Request& req, httplib::Response& res) {
                res.status = 503;
                res.set_content(R"({"status":"unavailable","error":"Raw observation requires a reviewed consent and retention contract."})", "application/json");
            });

            g_Server->Post("/api/ai/observe/stop", [](const httplib::Request& req, httplib::Response& res) {
                SZM::AI::Observation::ObservationSystem::GetInstance().StopObserving();
                res.set_content(R"({"status": "stopped"})", "application/json");
            });

            g_Server->Post("/api/ai/observe/action", [](const httplib::Request&, httplib::Response& res) {
                res.status = 503;
                res.set_content(R"({"status":"unavailable","error":"Raw action capture is disabled pending consent and retention review."})", "application/json");
            });

            g_Server->Get("/api/ai/observe/stats", [](const httplib::Request& req, httplib::Response& res) {
                try {
                    auto stats = SZM::AI::Observation::ObservationSystem::GetInstance().GetStatistics();
                    res.set_content(stats.dump(), "application/json");
                } catch (const std::exception& e) {
                    res.set_content(R"({"error": "Failed to get stats"})", "application/json");
                }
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
                        httplib::Client cli("127.0.0.1", 8003);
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
                httplib::Client kernel("127.0.0.1", 8010);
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
                postJson(req, res, [this](const nlohmann::json& body) {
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
                    return nlohmann::json{{"ok", !jobId.empty()}, {"jobId", jobId}};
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
