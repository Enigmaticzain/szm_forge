#include "LegendaryCore/SkillSystem.hpp"

#include <stdexcept>

namespace SZM::AI::Legendary {
namespace {

constexpr const char* kSkillUnavailable =
    "AI skill progression is unavailable: no validated training provider is configured.";

} // namespace

SkillSystem& SkillSystem::GetInstance() {
    static SkillSystem instance;
    return instance;
}

void SkillSystem::RegisterSkill(const SkillDefinition& skill) {
    if (skill.id.empty()) throw std::invalid_argument("Skill id must not be empty");
    skill_definitions[skill.id] = skill;
    SkillCapability cap;
    cap.skill_id = skill.id;
    cap.current_level = 0;
    cap.confidence = std::nullopt;
    skill_capabilities[skill.id] = cap;
    skill_xp[skill.id] = 0.0f;
}

void SkillSystem::RegisterSkillTree(const std::vector<SkillDefinition>& skills) {
    for (const auto& skill : skills) RegisterSkill(skill);
}

void SkillSystem::AwardXP(const std::string&, float) {
    throw std::runtime_error(kSkillUnavailable);
}

bool SkillSystem::TryLevelUp(const std::string&) {
    throw std::runtime_error(kSkillUnavailable);
}

void SkillSystem::UnlockCapability(const std::string&, const std::string&) {
    throw std::runtime_error(kSkillUnavailable);
}

SkillCapability SkillSystem::GetSkillCapability(const std::string& skill_id) {
    auto it = skill_capabilities.find(skill_id);
    return it == skill_capabilities.end() ? SkillCapability{} : it->second;
}

std::vector<SkillCapability> SkillSystem::GetAllCapabilities() {
    std::vector<SkillCapability> result;
    for (const auto& [id, cap] : skill_capabilities) result.push_back(cap);
    return result;
}

std::vector<std::string> SkillSystem::GetUnlockedCapabilities() {
    std::vector<std::string> result;
    for (const auto& [id, cap] : skill_capabilities) {
        result.insert(result.end(), cap.unlocked_capabilities.begin(), cap.unlocked_capabilities.end());
    }
    return result;
}

bool SkillSystem::IsSkillUnlocked(const std::string& skill_id) {
    const auto it = skill_capabilities.find(skill_id);
    return it != skill_capabilities.end() && it->second.current_level > 0;
}

bool SkillSystem::CanLearnSkill(const std::string& skill_id) {
    const auto it = skill_definitions.find(skill_id);
    if (it == skill_definitions.end()) return false;
    for (const auto& prerequisite : it->second.prerequisite_skills) {
        if (!IsSkillUnlocked(prerequisite)) return false;
    }
    return true;
}

json SkillSystem::GetSkillGraph() {
    json graph = json::object();
    for (const auto& [id, def] : skill_definitions) {
        json node;
        node["id"] = id;
        node["name"] = def.name;
        node["category"] = static_cast<int>(def.category);
        node["prerequisites"] = def.prerequisite_skills;
        node["unlocks"] = def.unlocks_skills;
        const auto cap = skill_capabilities.find(id);
        if (cap != skill_capabilities.end()) {
            node["level"] = cap->second.current_level;
            node["confidence"] = cap->second.confidence
                ? json(*cap->second.confidence) : json(nullptr);
        }
        graph[id] = std::move(node);
    }
    return graph;
}

json SkillSystem::GetSkillProgressionPath(const std::string& target_skill) {
    json path;
    path["target"] = target_skill;
    path["required_prerequisites"] = json::array();
    const auto it = skill_definitions.find(target_skill);
    if (it != skill_definitions.end()) {
        path["required_prerequisites"] = it->second.prerequisite_skills;
    }
    return path;
}

float SkillSystem::GetOverallProgress() {
    if (skill_capabilities.empty()) return 0.0f;
    float total = 0.0f;
    for (const auto& [id, cap] : skill_capabilities) total += cap.current_level;
    return total / (skill_capabilities.size() * 5.0f);
}

json SkillSystem::GetSkillStatistics() {
    json stats;
    stats["total_skills"] = skill_definitions.size();
    stats["unlocked_skills"] = 0;
    stats["average_level"] = 0.0f;
    stats["overall_progress"] = GetOverallProgress();
    int unlocked = 0;
    float total_level = 0.0f;
    for (const auto& [id, cap] : skill_capabilities) {
        if (cap.current_level > 0) ++unlocked;
        total_level += cap.current_level;
    }
    stats["unlocked_skills"] = unlocked;
    if (!skill_capabilities.empty()) stats["average_level"] = total_level / skill_capabilities.size();
    return stats;
}

void SkillSystem::InitializeFoundationSkills() { throw std::runtime_error(kSkillUnavailable); }
void SkillSystem::InitializeEngineeringSkills() { throw std::runtime_error(kSkillUnavailable); }
void SkillSystem::InitializeSimulationSkills() { throw std::runtime_error(kSkillUnavailable); }

} // namespace SZM::AI::Legendary
