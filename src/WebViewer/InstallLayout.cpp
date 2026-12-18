#include "InstallLayout.hpp"

#include "szm_native_build_info.h"

#include <array>
#include <cctype>
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iomanip>
#include <mutex>
#include <sstream>
#include <system_error>

#if defined(__linux__)
#include <unistd.h>
#endif

namespace SZM::WebViewer {
namespace fs = std::filesystem;

namespace {

std::mutex g_Mutex;
UiResolution g_Active{};

// Compact FIPS 180-4 SHA-256 (no external crypto dependency).
class Sha256 {
public:
    void Update(const unsigned char* data, std::size_t size) {
        for (std::size_t i = 0; i < size; ++i) {
            m_Block[m_BlockLen++] = data[i];
            if (m_BlockLen == 64) { Transform(); m_BitLen += 512; m_BlockLen = 0; }
        }
    }
    std::string HexDigest() {
        std::size_t i = m_BlockLen;
        m_Block[i++] = 0x80;
        if (m_BlockLen >= 56) {
            while (i < 64) m_Block[i++] = 0;
            Transform();
            i = 0;
        }
        while (i < 56) m_Block[i++] = 0;
        m_BitLen += static_cast<std::uint64_t>(m_BlockLen) * 8;
        for (int b = 0; b < 8; ++b) m_Block[63 - b] = static_cast<unsigned char>(m_BitLen >> (8 * b));
        Transform();
        std::ostringstream out;
        for (auto word : m_State) out << std::hex << std::setw(8) << std::setfill('0') << word;
        return out.str();
    }

private:
    static constexpr std::array<std::uint32_t, 64> K{
        0x428a2f98, 0x71374491, 0xb5c0fbcf, 0xe9b5dba5, 0x3956c25b, 0x59f111f1, 0x923f82a4, 0xab1c5ed5,
        0xd807aa98, 0x12835b01, 0x243185be, 0x550c7dc3, 0x72be5d74, 0x80deb1fe, 0x9bdc06a7, 0xc19bf174,
        0xe49b69c1, 0xefbe4786, 0x0fc19dc6, 0x240ca1cc, 0x2de92c6f, 0x4a7484aa, 0x5cb0a9dc, 0x76f988da,
        0x983e5152, 0xa831c66d, 0xb00327c8, 0xbf597fc7, 0xc6e00bf3, 0xd5a79147, 0x06ca6351, 0x14292967,
        0x27b70a85, 0x2e1b2138, 0x4d2c6dfc, 0x53380d13, 0x650a7354, 0x766a0abb, 0x81c2c92e, 0x92722c85,
        0xa2bfe8a1, 0xa81a664b, 0xc24b8b70, 0xc76c51a3, 0xd192e819, 0xd6990624, 0xf40e3585, 0x106aa070,
        0x19a4c116, 0x1e376c08, 0x2748774c, 0x34b0bcb5, 0x391c0cb3, 0x4ed8aa4a, 0x5b9cca4f, 0x682e6ff3,
        0x748f82ee, 0x78a5636f, 0x84c87814, 0x8cc70208, 0x90befffa, 0xa4506ceb, 0xbef9a3f7, 0xc67178f2};
    static std::uint32_t Rotr(std::uint32_t x, int n) { return (x >> n) | (x << (32 - n)); }
    void Transform() {
        std::uint32_t w[64];
        for (int i = 0; i < 16; ++i) {
            w[i] = (std::uint32_t(m_Block[4 * i]) << 24) | (std::uint32_t(m_Block[4 * i + 1]) << 16) |
                   (std::uint32_t(m_Block[4 * i + 2]) << 8) | std::uint32_t(m_Block[4 * i + 3]);
        }
        for (int i = 16; i < 64; ++i) {
            const std::uint32_t s0 = Rotr(w[i - 15], 7) ^ Rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
            const std::uint32_t s1 = Rotr(w[i - 2], 17) ^ Rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
            w[i] = w[i - 16] + s0 + w[i - 7] + s1;
        }
        std::uint32_t a = m_State[0], b = m_State[1], c = m_State[2], d = m_State[3];
        std::uint32_t e = m_State[4], f = m_State[5], g = m_State[6], h = m_State[7];
        for (int i = 0; i < 64; ++i) {
            const std::uint32_t t1 = h + (Rotr(e, 6) ^ Rotr(e, 11) ^ Rotr(e, 25)) + ((e & f) ^ (~e & g)) + K[i] + w[i];
            const std::uint32_t t2 = (Rotr(a, 2) ^ Rotr(a, 13) ^ Rotr(a, 22)) + ((a & b) ^ (a & c) ^ (b & c));
            h = g; g = f; f = e; e = d + t1; d = c; c = b; b = a; a = t1 + t2;
        }
        m_State[0] += a; m_State[1] += b; m_State[2] += c; m_State[3] += d;
        m_State[4] += e; m_State[5] += f; m_State[6] += g; m_State[7] += h;
    }
    std::array<std::uint32_t, 8> m_State{0x6a09e667, 0xbb67ae85, 0x3c6ef372, 0xa54ff53a,
                                         0x510e527f, 0x9b05688c, 0x1f83d9ab, 0x5be0cd19};
    std::array<unsigned char, 64> m_Block{};
    std::size_t m_BlockLen = 0;
    std::uint64_t m_BitLen = 0;
};

bool HasIndex(const fs::path& dir) {
    std::error_code ec;
    return !dir.empty() && fs::is_regular_file(dir / "index.html", ec);
}

nlohmann::json ReadManifest(const fs::path& dir) {
    std::ifstream in(dir / "build-info.json");
    if (!in) return nullptr;
    auto parsed = nlohmann::json::parse(in, nullptr, false);
    return parsed.is_discarded() ? nlohmann::json(nullptr) : parsed;
}

} // namespace

std::string Sha256File(const fs::path& file) {
    std::ifstream in(file, std::ios::binary);
    if (!in) return {};
    Sha256 hash;
    std::array<char, 1 << 16> buffer{};
    while (in) {
        in.read(buffer.data(), static_cast<std::streamsize>(buffer.size()));
        const auto got = in.gcount();
        if (got > 0) hash.Update(reinterpret_cast<const unsigned char*>(buffer.data()), static_cast<std::size_t>(got));
    }
    return hash.HexDigest();
}

fs::path ExecutableDirectory() {
#if defined(__linux__)
    std::error_code ec;
    const auto exe = fs::read_symlink("/proc/self/exe", ec);
    if (!ec) return exe.parent_path();
#endif
    std::error_code cwdError;
    return fs::current_path(cwdError);
}

UiResolution ResolveUiBundle(const std::string& explicitPath, const std::string& devUiPath) {
    UiResolution result;
    std::vector<std::pair<fs::path, std::string>> candidates;
    if (const char* env = std::getenv("SZM_UI_DIST"); env && *env) {
        candidates.emplace_back(fs::path(env), "env");
    }
    if (!explicitPath.empty()) {
        candidates.emplace_back(fs::path(explicitPath) / "dist", "configured");
        candidates.emplace_back(fs::path(explicitPath), "configured");
    }
    const fs::path exeDir = ExecutableDirectory();
    candidates.emplace_back(exeDir / "ui", "exe-adjacent");
    candidates.emplace_back(exeDir.parent_path() / "share" / "szm_forge" / "ui", "installed-share");
    if (!devUiPath.empty()) {
        candidates.emplace_back(fs::path(devUiPath) / "dist", "dev-checkout");
    }

    for (const auto& [dir, source] : candidates) {
        result.searched.push_back(dir.string());
        if (HasIndex(dir)) {
            std::error_code ec;
            result.distPath = fs::weakly_canonical(dir, ec);
            if (ec) result.distPath = dir;
            result.source = source;
            result.manifest = ReadManifest(result.distPath);
            result.indexSha256 = Sha256File(result.distPath / "index.html");
            return result;
        }
    }
    result.source = "none";
    result.manifest = nullptr;
    return result;
}

void SetActiveUiResolution(const UiResolution& resolution) {
    std::lock_guard<std::mutex> lock(g_Mutex);
    g_Active = resolution;
}

const UiResolution& ActiveUiResolution() {
    std::lock_guard<std::mutex> lock(g_Mutex);
    return g_Active;
}

nlohmann::json BuildIdentityJson() {
    const UiResolution& ui = ActiveUiResolution();
    nlohmann::json native = {
        {"git_sha", SZM_NATIVE_GIT_SHA},
        // Also readable offline without running a downloaded executable.
        {"workshop_identity", "SZM_BUILD_ID=" SZM_NATIVE_GIT_SHA},
        {"workshop_layout", "SZM_UI_LAYOUT=installed-v1"},
        {"dirty", SZM_NATIVE_DIRTY != 0},
        {"build_time", SZM_NATIVE_BUILD_TIME},
        {"executable_dir", ExecutableDirectory().string()},
    };
    nlohmann::json uiJson = {
        {"found", !ui.distPath.empty()},
        {"path", ui.distPath.string()},
        {"source", ui.source},
        {"searched", ui.searched},
        {"index_html_sha256", ui.indexSha256},
        {"manifest", ui.manifest},
    };
    bool manifestMatchesBytes = false;
    bool sameCommit = false;
    if (ui.manifest.is_object()) {
        manifestMatchesBytes = ui.manifest.value("index_html_sha256", std::string{}) == ui.indexSha256;
        sameCommit = ui.manifest.value("git_sha", std::string{}) == SZM_NATIVE_GIT_SHA;
    }
    uiJson["manifest_matches_served_bytes"] = manifestMatchesBytes;
    uiJson["same_commit_as_native"] = sameCommit;
    return {{"native", native}, {"ui", uiJson}, {"warning", UiIdentityWarning()}};
}

std::string UiIdentityWarning() {
    const UiResolution& ui = ActiveUiResolution();
    if (ui.distPath.empty()) return "No UI bundle found; searched " + std::to_string(ui.searched.size()) + " locations.";
    if (!ui.manifest.is_object()) return "UI bundle has no build-info.json; its source revision is unknown.";
    if (ui.manifest.value("index_html_sha256", std::string{}) != ui.indexSha256)
        return "UI index.html does not match its build-info.json (modified or stale bundle).";
    if (ui.manifest.value("git_sha", std::string{}) != SZM_NATIVE_GIT_SHA)
        return "UI bundle was built from a different commit than the desktop executable.";
    if (ui.manifest.value("dirty", false))
        return "UI bundle was built from locally modified sources.";
    return {};
}

namespace {
std::string EscapeHtml(const std::string& text) {
    std::string out;
    out.reserve(text.size());
    for (const char c : text) {
        switch (c) {
            case '&': out += "&amp;"; break;
            case '<': out += "&lt;"; break;
            case '>': out += "&gt;"; break;
            case '"': out += "&quot;"; break;
            default: out += c;
        }
    }
    return out;
}
} // namespace

std::string ErrorPageHtml(const std::string& title, const std::string& message, const std::string& details) {
    std::string page =
        "<!doctype html><html><head><meta charset=\"utf-8\"><title>SZM Forge</title>"
        "<style>body{background:#0a0a0f;color:#e8e8f0;font:14px system-ui,sans-serif;padding:48px}"
        "h1{color:#ff3355;font-size:20px}code,pre{color:#00d4ff;white-space:pre-wrap}</style></head><body>";
    page += "<h1>" + EscapeHtml(title) + "</h1><p>" + EscapeHtml(message) + "</p>";
    if (!details.empty()) page += "<pre>" + EscapeHtml(details) + "</pre>";
    page += "<p>Desktop build <code>" SZM_NATIVE_GIT_SHA "</code></p></body></html>";
    return page;
}

std::string ErrorPageDataUrl(const std::string& title, const std::string& message) {
    static const char* hex = "0123456789ABCDEF";
    std::string url = "data:text/html;charset=utf-8,";
    for (const unsigned char c : ErrorPageHtml(title, message)) {
        if (std::isalnum(c) || c == '-' || c == '_' || c == '.' || c == '~') {
            url += static_cast<char>(c);
        } else {
            url += '%';
            url += hex[c >> 4];
            url += hex[c & 0x0F];
        }
    }
    return url;
}

std::string MissingUiPageHtml() {
    std::string searched;
    for (const auto& candidate : ActiveUiResolution().searched) searched += candidate + "\n";
    return ErrorPageHtml(
        "SZM Forge user interface not found",
        "This desktop build could not find its UI bundle (index.html). Rebuild with "
        "'cmake --build <build dir>' or reinstall the package. Locations searched, in order:",
        searched);
}

} // namespace SZM::WebViewer
