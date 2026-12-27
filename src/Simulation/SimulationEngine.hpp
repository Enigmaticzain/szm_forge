#pragma once

#include "SimulationComponent.hpp"
#include "Scheduler.hpp"
#include "../Scene/Scene.hpp"
#include "../Scene/SceneSystems.hpp"
#include <vector>
#include <memory>
#include <cstdint>
#include <atomic>
#include <mutex>
#include <thread>
#include <unordered_map>
#include <array>
#include <string>
#include <utility>
#include <vector>

namespace SZM {

/**
 * @class SimulationEngine
 * @brief Minimal physics engine: stress = force/area, temp += heat*dt
 *        Publishes "SimulationTick" event with component states.
 */
class SimulationEngine {
public:
    static SimulationEngine& GetInstance() {
        static SimulationEngine instance;
        return instance;
    }

    SimulationEngine(const SimulationEngine&)            = delete;
    SimulationEngine& operator=(const SimulationEngine&) = delete;

    // Lifecycle
    void Init();
    void Tick(double deltaTime);
    void Shutdown();

    // Component management
    uint32_t AddComponent(const std::string& name);
    /// Explicit materials must resolve in the native library. Returns 0 without
    /// registering a component when material or dimensions are invalid.
    uint32_t AddComponent(const std::string& name,
                          const std::string& materialId,
                          float area,
                          float thickness);
    void RemoveComponent(uint32_t id);
    void ClearAllComponents();
    
    /// Retrieve a component by ID (non-const accessor for modification)
    SimulationComponent* GetComponent(uint32_t id);
    
    /// Retrieve a component by ID (const accessor for read-only access)
    const SimulationComponent* GetComponent(uint32_t id) const;
    
    /// Get all components (const reference)
    const std::vector<std::unique_ptr<SimulationComponent>>& GetComponents() const {
        return m_Components;
    }
    
    /// Access the ECS hierarchical scene graph (EnTT registry + hierarchy).
    SceneGraph::Scene* GetScene() { return m_Scene.get(); }

    /// Access the ECS system pipeline (transform, structural/thermal).
    SceneGraph::SystemScheduler* GetEcsScheduler() { return m_EcsScheduler.get(); }

    /// Entity backing a legacy component id, or entt::null when unlinked.
    SceneGraph::Entity GetEntityForComponent(uint32_t id) const;
    
    static bool CanUseMaterial(const std::string& materialId);
    bool SetComponentMaterial(uint32_t id, const std::string& materialId);
    bool SetComponentGeometry(uint32_t id, float area, float thickness);

    // Setters for testing
    void SetForce(uint32_t id, float force);
    void SetHeatInput(uint32_t id, float heat);

    // Dispatch an async FEA job to the Python bridge (port 8003)
    void DispatchCalculiXJob(uint32_t componentId);

    /**
     * Externally produced Tet4 mesh (CAD mesher / API client) solved with the
     * validated in-house LinearStaticSolver. Runs asynchronously and publishes
     * nodal stress/displacement fields for the viewport.
     */
    struct Tet4MeshPayload {
        std::vector<Geometry::Vector3> nodes;              // [m], 0-based indices
        std::vector<std::array<uint32_t, 4>> elements;      // C3D4 connectivity
        std::vector<uint32_t> fixedNodeIds;                 // clamped nodes (u=v=w=0)
        std::vector<std::pair<uint32_t, Geometry::Vector3>> loads; // node, force [N]
        std::string source = "client_mesh";                 // provenance label
    };

    /// @return false when the payload is invalid, a job is already in flight or
    /// no FEA module was compiled in. Failures are logged, never faked.
    bool SubmitTet4Mesh(uint32_t componentId, const Tet4MeshPayload& mesh);

    // Access to scheduler
    Scheduler& GetScheduler() { return *m_Scheduler; }

    // Pause state
    bool IsPaused() const { return m_IsPaused; }
    void SetPaused(bool paused) { m_IsPaused = paused; }

    // Time scale for simulation speed control (1.0 = realtime)
    void SetTimeScale(double scale) { m_TimeScale = std::max(0.0, scale); }
    double GetTimeScale() const { return m_TimeScale; }

private:
    uint32_t RegisterComponent(std::unique_ptr<SimulationComponent> comp);
    SimulationEngine();
    ~SimulationEngine();

private:
    struct CcxResultUpdate {
        uint32_t componentId = 0;
        uint64_t generation = 0;
        float stress = 0.0f;
        float maxDisplacement = 0.0f;
        float stressRatio = 0.0f;
        bool isDangerous = false;
        std::string inputSignature;
        std::string solver;
        std::string meshSource;
        std::vector<Geometry::Vector3> nodePositions;
        std::vector<std::array<uint32_t, 4>> elements;
        std::vector<std::array<uint32_t, 3>> surfaceTriangles;
        std::vector<float> nodalStress;
        std::vector<Geometry::Vector3> nodalDisplacement;
    };

    std::vector<std::unique_ptr<SimulationComponent>> m_Components;
    std::unique_ptr<Scheduler> m_Scheduler;
    std::unique_ptr<SceneGraph::Scene> m_Scene;
    std::unique_ptr<SceneGraph::SystemScheduler> m_EcsScheduler;
    std::unordered_map<uint32_t, SceneGraph::Entity> m_EntityByComponentId;

    // ECS bridge: push legacy state into components, pull results back out.
    void InvalidateFea(SimulationComponent& comp);
    void SyncComponentToEcs(const SimulationComponent& comp);
    void SyncEcsToComponent(SimulationComponent& comp);
    uint32_t m_NextComponentId = 1;
    uint64_t m_NextComponentGeneration = 1;
    bool m_IsInitialized = false;
    bool m_IsPaused = false;
    double m_TimeScale = 1.0;

    // CalculiX async dispatch: tracks in-flight worker threads and marshals results safely
    std::unordered_map<uint32_t, std::thread> m_CcxThreads;
    std::unordered_map<uint32_t, std::string> m_CcxSuccessfulSignatures;
    std::vector<uint32_t> m_FinishedCcxIds;
    std::vector<CcxResultUpdate> m_PendingCcxResults;
    std::atomic<bool> m_ShuttingDown{false};
    std::mutex m_CcxMutex;
    
    // Constants
    static constexpr float MAX_TEMP_K = 373.15f; // 100°C
    static constexpr float AMBIENT_TEMP_K = 293.15f; // 20°C
    static constexpr float HEAT_DISSIPATION_RATE = 0.1f; // W/K
};

} // namespace SZM
