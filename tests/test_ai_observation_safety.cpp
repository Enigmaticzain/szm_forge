#include "AI/ObservationSystem/ObservationSystem.hpp"
#include "AI/VisionSystem/VisionSystem.hpp"
#include "AI/LearningIntegration/LearningIntegration.hpp"

#include <algorithm>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>

#define REQUIRE(condition) \
    do { \
        if (!(condition)) { \
            std::cerr << "Requirement failed at line " << __LINE__ \
                      << ": " #condition << '\n'; \
            return 1; \
        } \
    } while (false)

int main() {
    using namespace SZM::AI;
    const auto suffix = std::to_string(
        std::chrono::steady_clock::now().time_since_epoch().count()
    );

    auto& observation = Observation::ObservationSystem::GetInstance();
    observation.Initialize();
    REQUIRE(!observation.HasConsent());
    REQUIRE(!observation.StartObserving());

    const auto unconsented_path =
        std::filesystem::temp_directory_path() / ("szm_unconsented_" + suffix + ".json");
    std::filesystem::remove(unconsented_path);
    observation.SaveObservations(unconsented_path.string());
    REQUIRE(!std::filesystem::exists(unconsented_path));

    REQUIRE(observation.SetConsentForCurrentSession(true));
    REQUIRE(observation.StartObserving());

    Observation::ActionContext context;
    context.window_title = "private window";
    context.application_name = "private application";
    context.focused_element_text = "private field";
    observation.RecordKeyboardInput("private typed text", context);

    const auto actions = observation.QueryActions(Observation::ActionType::KEYBOARD_TYPING);
    REQUIRE(actions.size() == 1);
    REQUIRE(actions.front().description == "Keyboard typing");
    REQUIRE(actions.front().text_typed.empty());
    REQUIRE(actions.front().context.window_title.empty());
    REQUIRE(actions.front().context.application_name.empty());
    REQUIRE(actions.front().context.focused_element_text.empty());
    REQUIRE(actions.front().screenshot_before.empty());
    REQUIRE(actions.front().result.message.empty());
    REQUIRE(actions.front().result.result_data.empty());

    const auto session = observation.StartSession("private session goal");
    REQUIRE(!session.id.empty());
    REQUIRE(session.goal.find("private session goal") == std::string::npos);

    const auto observations_path =
        std::filesystem::temp_directory_path() / ("szm_observations_" + suffix + ".json");
    const auto patterns_path =
        std::filesystem::temp_directory_path() / ("szm_patterns_" + suffix + ".json");
    observation.SaveObservations(observations_path.string());
    observation.ExportPatterns(patterns_path.string());
    REQUIRE(std::filesystem::exists(observations_path));
    REQUIRE(std::filesystem::exists(patterns_path));

    REQUIRE(observation.RevokeConsent());
    REQUIRE(!observation.HasConsent());
    REQUIRE(!observation.IsObserving());
    REQUIRE(observation.QueryActions(Observation::ActionType::KEYBOARD_TYPING).empty());
    REQUIRE(observation.GetRecentSessions().empty());
    REQUIRE(!std::filesystem::exists(observations_path));
    REQUIRE(!std::filesystem::exists(patterns_path));

    const auto capture = Vision::VisionSystem::GetInstance().CaptureScreen();
    REQUIRE(!capture.available);
    REQUIRE(capture.image.empty());
    REQUIRE(!capture.error.empty());

    observation.Shutdown();

    auto& learning = Learning::LearningIntegration::GetInstance();
    Learning::LearningConfig config;
    config.save_directory = (std::filesystem::temp_directory_path() / ("szm_ai_state_" + suffix)).string();
    std::filesystem::create_directories(config.save_directory);
    learning.SetConfig(config);
    learning.Initialize();
    REQUIRE(learning.SetObservationConsent(true));
    REQUIRE(learning.StartObservation());
    auto& memory = Legendary::MemoryEngine::GetInstance();
    observation.RecordMouseClick(5, 6, 1, 1, {});
    const auto recorded_clicks = observation.QueryActions(Observation::ActionType::MOUSE_CLICK);
    REQUIRE(recorded_clicks.size() == 1);
    const auto action_id = recorded_clicks.front().id;
    learning.LearnFromSuccess(action_id);
    learning.LearnFromFailure(action_id, "private failure details");
    const auto success_memory_id = "success_" + action_id;
    const auto failure_memory_id = "failure_" + action_id;
    REQUIRE(memory.GetMemoryById(success_memory_id).id == success_memory_id);
    const auto failures_before_revoke = memory.GetFailureHistory();
    REQUIRE(std::any_of(
        failures_before_revoke.begin(),
        failures_before_revoke.end(),
        [&failure_memory_id](const Legendary::FailureRecord& failure) {
            return failure.id == failure_memory_id;
        }
    ));
    learning.StoreInMemory("last_screen_analysis", {{"private", "screen data"}});
    const auto state_base = std::filesystem::path(config.save_directory) / "consented_state";
    learning.SaveState(state_base.string());
    const auto observations_file = state_base.string() + "_observations.json";
    const auto patterns_file = state_base.string() + "_patterns.json";
    const auto memory_file = state_base.string() + "_memory.json";
    REQUIRE(std::filesystem::exists(observations_file));
    REQUIRE(std::filesystem::exists(patterns_file));
    REQUIRE(std::filesystem::exists(memory_file));

    std::filesystem::remove(memory_file);
    std::filesystem::create_directory(memory_file);
    const auto blocking_file = std::filesystem::path(memory_file) / "private";
    std::ofstream(blocking_file) << "private";
    REQUIRE(!learning.SetObservationConsent(false));
    REQUIRE(std::filesystem::exists(blocking_file));

    std::filesystem::remove(blocking_file);
    std::filesystem::remove(memory_file);
    std::ofstream(memory_file) << "private";

    REQUIRE(learning.SetObservationConsent(false));
    REQUIRE(learning.RetrieveFromMemory("last_screen_analysis").empty());
    REQUIRE(memory.GetMemoryById(success_memory_id).id.empty());
    const auto failures_after_revoke = memory.GetFailureHistory();
    REQUIRE(std::none_of(
        failures_after_revoke.begin(),
        failures_after_revoke.end(),
        [&failure_memory_id](const Legendary::FailureRecord& failure) {
            return failure.id == failure_memory_id;
        }
    ));
    REQUIRE(!std::filesystem::exists(observations_file));
    REQUIRE(!std::filesystem::exists(patterns_file));
    REQUIRE(!std::filesystem::exists(memory_file));
    learning.Shutdown();
    std::filesystem::remove(config.save_directory);
    return 0;
}
