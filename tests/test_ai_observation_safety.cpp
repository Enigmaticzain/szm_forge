#include "AI/ObservationSystem/ObservationSystem.hpp"
#include "AI/VisionSystem/VisionSystem.hpp"
#include "AI/LearningIntegration/LearningIntegration.hpp"

#include <algorithm>
#include <cassert>
#include <chrono>
#include <filesystem>
#include <fstream>
#include <string>

int main() {
    using namespace SZM::AI;
    const auto suffix = std::to_string(
        std::chrono::steady_clock::now().time_since_epoch().count()
    );

    auto& observation = Observation::ObservationSystem::GetInstance();
    observation.Initialize();
    assert(!observation.HasConsent());
    assert(!observation.StartObserving());

    const auto unconsented_path =
        std::filesystem::temp_directory_path() / ("szm_unconsented_" + suffix + ".json");
    std::filesystem::remove(unconsented_path);
    observation.SaveObservations(unconsented_path.string());
    assert(!std::filesystem::exists(unconsented_path));

    assert(observation.SetConsentForCurrentSession(true));
    assert(observation.StartObserving());

    Observation::ActionContext context;
    context.window_title = "private window";
    context.application_name = "private application";
    context.focused_element_text = "private field";
    observation.RecordKeyboardInput("private typed text", context);

    const auto actions = observation.QueryActions(Observation::ActionType::KEYBOARD_TYPING);
    assert(actions.size() == 1);
    assert(actions.front().description == "Keyboard typing");
    assert(actions.front().text_typed.empty());
    assert(actions.front().context.window_title.empty());
    assert(actions.front().context.application_name.empty());
    assert(actions.front().context.focused_element_text.empty());
    assert(actions.front().screenshot_before.empty());
    assert(actions.front().result.message.empty());
    assert(actions.front().result.result_data.empty());

    const auto session = observation.StartSession("private session goal");
    assert(!session.id.empty());
    assert(session.goal.find("private session goal") == std::string::npos);

    const auto observations_path =
        std::filesystem::temp_directory_path() / ("szm_observations_" + suffix + ".json");
    const auto patterns_path =
        std::filesystem::temp_directory_path() / ("szm_patterns_" + suffix + ".json");
    observation.SaveObservations(observations_path.string());
    observation.ExportPatterns(patterns_path.string());
    assert(std::filesystem::exists(observations_path));
    assert(std::filesystem::exists(patterns_path));

    assert(observation.RevokeConsent());
    assert(!observation.HasConsent());
    assert(!observation.IsObserving());
    assert(observation.QueryActions(Observation::ActionType::KEYBOARD_TYPING).empty());
    assert(observation.GetRecentSessions().empty());
    assert(!std::filesystem::exists(observations_path));
    assert(!std::filesystem::exists(patterns_path));

    const auto capture = Vision::VisionSystem::GetInstance().CaptureScreen();
    assert(!capture.available);
    assert(capture.image.empty());
    assert(!capture.error.empty());

    observation.Shutdown();

    auto& learning = Learning::LearningIntegration::GetInstance();
    Learning::LearningConfig config;
    config.save_directory = (std::filesystem::temp_directory_path() / ("szm_ai_state_" + suffix)).string();
    std::filesystem::create_directories(config.save_directory);
    learning.SetConfig(config);
    learning.Initialize();
    assert(learning.SetObservationConsent(true));
    assert(learning.StartObservation());
    auto& memory = Legendary::MemoryEngine::GetInstance();
    observation.RecordMouseClick(5, 6, 1, 1, {});
    const auto recorded_clicks = observation.QueryActions(Observation::ActionType::MOUSE_CLICK);
    assert(recorded_clicks.size() == 1);
    const auto action_id = recorded_clicks.front().id;
    learning.LearnFromSuccess(action_id);
    learning.LearnFromFailure(action_id, "private failure details");
    const auto success_memory_id = "success_" + action_id;
    const auto failure_memory_id = "failure_" + action_id;
    assert(memory.GetMemoryById(success_memory_id).id == success_memory_id);
    const auto failures_before_revoke = memory.GetFailureHistory();
    assert(std::any_of(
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
    assert(std::filesystem::exists(observations_file));
    assert(std::filesystem::exists(patterns_file));
    assert(std::filesystem::exists(memory_file));

    std::filesystem::remove(memory_file);
    std::filesystem::create_directory(memory_file);
    const auto blocking_file = std::filesystem::path(memory_file) / "private";
    std::ofstream(blocking_file) << "private";
    assert(!learning.SetObservationConsent(false));
    assert(std::filesystem::exists(blocking_file));

    std::filesystem::remove(blocking_file);
    std::filesystem::remove(memory_file);
    std::ofstream(memory_file) << "private";

    assert(learning.SetObservationConsent(false));
    assert(learning.RetrieveFromMemory("last_screen_analysis").empty());
    assert(memory.GetMemoryById(success_memory_id).id.empty());
    const auto failures_after_revoke = memory.GetFailureHistory();
    assert(std::none_of(
        failures_after_revoke.begin(),
        failures_after_revoke.end(),
        [&failure_memory_id](const Legendary::FailureRecord& failure) {
            return failure.id == failure_memory_id;
        }
    ));
    assert(!std::filesystem::exists(observations_file));
    assert(!std::filesystem::exists(patterns_file));
    assert(!std::filesystem::exists(memory_file));
    learning.Shutdown();
    std::filesystem::remove(config.save_directory);
    return 0;
}
