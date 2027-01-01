#include "StructuralSolveService.hpp"
#include "FastAPIBridge.hpp"
#include "../Materials/MaterialDatabase.hpp"

#include <algorithm>
#include <cmath>
#include <string>

namespace SZM::WebAPI {

namespace {

constexpr float kG = 9.81f;

struct Member {
    std::string id;
    std::string name;
    std::string kind;
    float length = 0.75f;
    float width = 0.08f;
    float height = 0.08f;
    float cx = 0.0f;
    float cy = 0.0f;
    float cz = 0.0f;
    std::string materialId;
};

struct CrossSection {
    float area = 0.0f;
    float I = 0.0f;
    float c = 0.0f;
};

CrossSection crossSection(const Member& m) {
    const float L = std::max(m.length, 1e-4f);
    const float W = std::max(m.width, 1e-4f);
    const float H = std::max(m.height, 1e-4f);

    if (m.kind == "rod") {
        const float d = W;
        const float r = d * 0.5f;
        const float area = static_cast<float>(M_PI) * r * r;
        const float I = static_cast<float>(M_PI) * std::pow(d, 4.0f) / 64.0f;
        return {area, I, d * 0.5f};
    }
    if (m.kind == "plate") {
        return {W * H, (W * H * H * H) / 12.0f, H * 0.5f};
    }
    const float area = W * H;
    float I = (W * H * H * H) / 12.0f;
    if (I <= 0.0f) {
        I = area * L * L / 12.0f;
    }
    return {area, I, H * 0.5f};
}

float vonMises(float axial, float bending) {
    return std::sqrt(axial * axial + bending * bending);
}

std::string statusFromRatio(float ratio) {
    if (!std::isfinite(ratio) || ratio < 0.0f) {
        return "UNAVAILABLE";
    }
    if (ratio >= 1.0f) {
        return "ABOVE_YIELD";
    }
    if (ratio >= 0.8f) {
        return "REVIEW_REQUIRED";
    }
    // This is an approximate tributary calculation, not a safety certificate.
    return "CALCULATED";
}

float loadShare(const Member& member, const std::vector<Member>& members) {
    float totalW = 0.0f;
    std::vector<float> weights;
    weights.reserve(members.size());
    for (const auto& m : members) {
        const auto cs = crossSection(m);
        const float massProxy = cs.area * m.length;
        weights.push_back(massProxy);
        totalW += massProxy;
    }

    const auto it = std::find_if(members.begin(), members.end(),
        [&](const Member& m) { return m.id == member.id; });
    const std::size_t idx = static_cast<std::size_t>(std::distance(members.begin(), it));
    const float base = totalW > 0.0f ? weights[idx] / totalW : 1.0f / static_cast<float>(members.size());

    float maxY = 0.0f;
    for (const auto& m : members) {
        maxY = std::max(maxY, m.cy + m.length);
    }
    const float topness = (member.cy + member.length) / (maxY > 0.0f ? maxY : 1.0f);
    const float blend = base * 0.4f + topness * 0.6f;

    float sum = 0.0f;
    for (const auto& m : members) {
        const auto cs = crossSection(m);
        const float my = std::max(maxY, 1e-6f);
        const float t = (m.cy + m.length) / my;
        const float w = base * 0.4f + t * 0.6f;
        sum += w * cs.area * m.length;
    }
    const auto csM = crossSection(member);
    return sum > 0.0f ? (blend * csM.area * member.length) / sum : 1.0f / static_cast<float>(members.size());
}

Member parseMember(const nlohmann::json& j) {
    Member m;
    m.id = j.value("id", "");
    m.name = j.value("name", "Member");
    m.kind = j.value("kind", "beam");
    m.length = j.value("length", 0.75f);
    m.width = j.value("width", 0.08f);
    m.height = j.value("height", 0.08f);
    m.cx = j.value("cx", 0.0f);
    m.cy = j.value("cy", 0.0f);
    m.cz = j.value("cz", 0.0f);
    m.materialId = j.value("materialId", "");
    return m;
}

} // namespace

nlohmann::json StructuralSolveService::Solve(const nlohmann::json& body, Telemetry telemetry) {
    try {
        auto& db = Materials::MaterialDatabase::GetInstance();
        db.LoadStandardLibraries();

        const auto membersJson = body.value("members", nlohmann::json::array());
        if (!membersJson.is_array()) {
            return {{"ok", false}, {"status", "unavailable"}, {"error", "Members must be an array."}};
        }
        if (membersJson.empty()) {
            return {{"ok", false}, {"status", "unavailable"}, {"error", "No members provided"}};
        }

        const std::string defaultMatId = body.value("materialId", "MAT-STEEL-STRUCT");
        const float loadKg = body.value("loadKg", 200.0f);
        if (!std::isfinite(loadKg) || loadKg < 0.0f) {
            return {{"ok", false}, {"status", "unavailable"},
                {"error", "Load must be a finite, non-negative number of kilograms."}};
        }
        const float totalN = loadKg * kG;

    std::vector<Member> members;
    members.reserve(membersJson.size());
    for (const auto& j : membersJson) {
        Member member = parseMember(j);
        if (member.kind != "beam" && member.kind != "rod" && member.kind != "plate" && member.kind != "block") {
            return {{"ok", false}, {"status", "unavailable"},
                {"error", "Member " + (member.name.empty() ? member.id : member.name) + " has an unsupported kind."}};
        }
        if (!std::isfinite(member.length) || !std::isfinite(member.width) ||
            !std::isfinite(member.height) || !std::isfinite(member.cx) ||
            !std::isfinite(member.cy) || !std::isfinite(member.cz) ||
            member.length <= 0.0f || member.width <= 0.0f || member.height <= 0.0f) {
            return {{"ok", false}, {"status", "unavailable"},
                {"error", "Member " + (member.name.empty() ? member.id : member.name) +
                    " has invalid dimensions or placement."}};
        }
        members.push_back(member);
    }

    nlohmann::json parts = nlohmann::json::array();
    for (const auto& m : members) {
        const std::string resolvedMatId = m.materialId.empty() ? defaultMatId : m.materialId;
        const auto matOpt = db.GetMaterial(resolvedMatId);
        if (!matOpt.has_value()) {
            return {{"ok", false}, {"status", "unavailable"}, {"error", "Unknown material ID: " + resolvedMatId}};
        }
        const auto& mat = *matOpt;
        if (!std::isfinite(mat.yieldStrength) || !std::isfinite(mat.youngsModulus)
            || mat.yieldStrength <= 0.0 || mat.youngsModulus <= 0.0) {
            return {{"ok", false}, {"status", "unavailable"},
                {"error", "Material lacks positive yield/elastic modulus: " + mat.id}};
        }

        const float yieldMPa = static_cast<float>(mat.yieldStrength);
        const float E_GPa = static_cast<float>(mat.youngsModulus);

        const auto cs = crossSection(m);
        const float share = loadShare(m, members);
        const float F = totalN * share;
        const float L = m.length;

        const float sigmaAxial = (F / std::max(cs.area, 1e-9f)) / 1e6f;
        const float M = (F * L) / 4.0f;
        const float sigmaBend = cs.I > 0.0f ? ((M * cs.c) / cs.I) / 1e6f : 0.0f;

        float sigma = vonMises(std::abs(sigmaAxial), std::abs(sigmaBend));

        if (m.kind == "rod") {
            const float E = E_GPa * 1e9f;
            const float r = std::max(m.width * 0.5f, 1e-4f);
            const float slenderness = L / r;
            if (slenderness > 80.0f) {
                const float Pcr = (static_cast<float>(M_PI * M_PI) * E * cs.I) / (4.0f * L * L);
                if (F > Pcr * 0.5f) {
                    sigma *= 1.0f + (F / std::max(Pcr, 1.0f)) * 0.35f;
                }
            }
        }

        const float ratio = yieldMPa > 0.0f ? sigma / yieldMPa : 0.0f;
        if (!std::isfinite(sigma) || !std::isfinite(ratio) || ratio < 0.0f) {
            return {{"ok", false}, {"status", "unavailable"},
                {"error", "Structural calculation did not produce a finite result for " + m.name}};
        }
        const std::string status = statusFromRatio(ratio);

        parts.push_back({
            {"name", m.name},
            {"stress_MPa", sigma},
            {"yield_MPa", yieldMPa},
            {"stressRatio", ratio},
            {"status", status},
            {"force_N", F},
            {"material", mat.name.empty() ? resolvedMatId : mat.name},
            {"kind", m.kind},
            {"cx", m.cx},
            {"cy", m.cy},
            {"cz", m.cz},
            {"length", m.length},
            {"width", m.width},
            {"height", m.height},
        });

    }

    // Publish snapshots only after every member has solved successfully.
    if (telemetry == Telemetry::Publish) {
        for (const auto& part : parts) {
            APIManager::GetInstance().PushComponentSnapshot(
                part.at("name").get<std::string>(),
                part.at("stress_MPa").get<float>(),
                25.0f,
                part.at("stressRatio").get<float>(),
                0.2f,
                0.0);
        }
    }

    return {
        {"ok", true},
        {"parts", parts},
        {"memberCount", members.size()},
        {"loadKg", loadKg},
        {"materialId", defaultMatId},
        {"solver", "SZM Structural (MaterialDatabase + tributary beam/rod mechanics)"},
        {"solver_scope", "simplified_tributary_euler_bernoulli"},
        {"qualification", "Approximate tributary calculation; not certified FEA or a safety case"},
    };
    } catch (const nlohmann::json::exception& e) {
        return {{"ok", false}, {"status", "unavailable"},
            {"error", std::string("Invalid structural request: ") + e.what()}};
    }
}

} // namespace SZM::WebAPI
