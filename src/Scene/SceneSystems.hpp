#pragma once

#include "Scene.hpp"

#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <type_traits>
#include <utility>
#include <vector>

namespace SZM::SceneGraph {

    /**
     * @brief Per-frame data handed to every ECS system.
     */
    struct SystemContext {
        Scene& scene;
        float deltaTime = 0.0f; ///< Seconds, already scaled by time dilation
        uint64_t frame = 0;     ///< Monotonic frame counter
    };

    /**
     * @class ISystem
     * @brief Base class for EnTT systems driven by SystemScheduler.
     *
     * Systems receive the whole scene rather than a view so they can compose
     * several component pools and mutate cached state (world transforms,
     * physics results) in a single pass.
     */
    class ISystem {
    public:
        virtual ~ISystem() = default;

        /// Stable name shown in the inspector and used for enable/disable.
        virtual const char* GetName() const = 0;

        /// Lower values run first.
        virtual int GetPriority() const { return 0; }

        /// Called once per scheduler update while enabled.
        virtual void OnUpdate(SystemContext& context) = 0;

        bool IsEnabled() const { return m_Enabled; }
        void SetEnabled(bool enabled) { m_Enabled = enabled; }

        double GetLastDurationMs() const { return m_LastDurationMs; }
        double GetAverageDurationMs() const { return m_AverageDurationMs; }
        uint64_t GetRunCount() const { return m_RunCount; }

        /// @internal Called by SystemScheduler after timing OnUpdate.
        void RecordDuration(double milliseconds) {
            m_LastDurationMs = milliseconds;
            ++m_RunCount;
            // Exponential moving average keeps the inspector readable without
            // storing an unbounded history per system.
            constexpr double kAlpha = 0.1;
            m_AverageDurationMs = (m_RunCount == 1)
                                      ? milliseconds
                                      : (m_AverageDurationMs * (1.0 - kAlpha)) + (milliseconds * kAlpha);
        }

        /// @internal Clear timing counters (used by SystemScheduler::ResetTimings).
        void ResetTiming() {
            m_LastDurationMs = 0.0;
            m_AverageDurationMs = 0.0;
            m_RunCount = 0;
        }

    private:
        bool m_Enabled = true;
        double m_LastDurationMs = 0.0;
        double m_AverageDurationMs = 0.0;
        uint64_t m_RunCount = 0;
    };

    /// Snapshot of one system's timing state, consumed by UI/API.
    struct SystemTiming {
        std::string name;
        bool enabled = true;
        int priority = 0;
        double lastDurationMs = 0.0;
        double averageDurationMs = 0.0;
        uint64_t runs = 0;
    };

    /**
     * @class SystemScheduler
     * @brief Priority-ordered, profiled system pipeline for a Scene.
     */
    class SystemScheduler {
    public:
        SystemScheduler() = default;

        /// Construct and register a system, returning a reference for tuning.
        template <typename T, typename... Args>
        T& AddSystem(Args&&... args) {
            static_assert(std::is_base_of_v<ISystem, T>, "Systems must derive from ISystem");
            auto system = std::make_unique<T>(std::forward<Args>(args)...);
            T& reference = *system;
            m_Systems.push_back(std::move(system));
            SortByPriority();
            return reference;
        }

        /// Remove a system by name. @return false when no such system exists.
        bool RemoveSystem(std::string_view name);

        /// Remove every registered system.
        void Clear();

        /// Run all enabled systems in priority order, timing each one.
        void Update(Scene& scene, float deltaTime);

        [[nodiscard]] std::size_t GetSystemCount() const { return m_Systems.size(); }
        [[nodiscard]] uint64_t GetFrameIndex() const { return m_FrameIndex; }
        [[nodiscard]] std::vector<SystemTiming> GetTimings() const;

        /// @return nullptr when the system is not registered.
        ISystem* FindSystem(std::string_view name);

        /// Enable/disable a system by name.
        bool SetSystemEnabled(std::string_view name, bool enabled);

        /// Zero the timing counters without removing systems.
        void ResetTimings();

    private:
        void SortByPriority();

        std::vector<std::unique_ptr<ISystem>> m_Systems;
        uint64_t m_FrameIndex = 0;
    };

    /**
     * @class TransformHierarchySystem
     * @brief Refreshes cached world transforms from the parent/child links.
     */
    class TransformHierarchySystem : public ISystem {
    public:
        const char* GetName() const override { return "TransformHierarchy"; }
        int GetPriority() const override { return 0; }
        void OnUpdate(SystemContext& context) override;

        /// Number of entities whose world transform was refreshed last frame.
        std::size_t GetLastEntityCount() const { return m_LastEntityCount; }

    private:
        std::size_t m_LastEntityCount = 0;
    };

    /**
     * @class StructuralThermalSystem
     * @brief ECS implementation of the baseline structural + thermal model.
     *
     * stress = force / area (Pa), with an explicit Euler integration of
     * thermal mass and Newtonian cooling. It reproduces the legacy
     * SimulationEngine tick maths exactly, but iterates EnTT pools instead of
     * a std::vector of heap-allocated components.
     */
    class StructuralThermalSystem : public ISystem {
    public:
        struct Config {
            float maxTemperatureK = 373.15f;  ///< 100 °C safety ceiling
            float ambientTemperatureK = 293.15f;
            float heatDissipationRate = 0.1f; ///< W/K-like cooling coefficient
            float specificHeat = 900.0f;      ///< J/(kg·K)
            float dangerThreshold = 0.8f;     ///< ratio above which an entity is flagged
            float fallbackDensity = 7850.0f;  ///< steel when no MaterialComponent exists
        };

        StructuralThermalSystem() = default;
        explicit StructuralThermalSystem(const Config& config) : m_Config(config) {}

        const char* GetName() const override { return "StructuralThermal"; }
        int GetPriority() const override { return 100; }
        void OnUpdate(SystemContext& context) override;

        const Config& GetConfig() const { return m_Config; }
        void SetConfig(const Config& config) { m_Config = config; }

        /// Entities evaluated during the last step.
        std::size_t GetLastStepCount() const { return m_LastStepCount; }

        /// Entities currently flagged as dangerous (stress or temperature).
        std::size_t GetDangerCount() const { return m_DangerCount; }

    private:
        Config m_Config{};
        std::size_t m_LastStepCount = 0;
        std::size_t m_DangerCount = 0;
    };

} // namespace SZM::SceneGraph
