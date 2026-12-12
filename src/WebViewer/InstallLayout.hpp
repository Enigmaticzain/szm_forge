#pragma once

// Locating the desktop UI bundle relative to the installed application.
//
// Search order (first directory containing index.html wins):
//   1. $SZM_UI_DIST                         explicit override
//   2. <exe dir>/ui                         build tree and portable bundle
//   3. <exe dir>/../share/szm_forge/ui      AppImage / installed prefix
//   4. <dev source>/dist                    developer checkout (compile-time)
//
// The developer checkout comes last so an installed or packaged app never
// silently serves a different checkout's bundle. The result records every
// path searched so a missing bundle can be reported, not hidden.

#include <nlohmann/json.hpp>

#include <filesystem>
#include <string>
#include <vector>

namespace SZM::WebViewer {

struct UiResolution {
    std::filesystem::path distPath;          // empty when no bundle was found
    std::string source;                      // env | exe-adjacent | installed-share | dev-checkout | none
    std::vector<std::string> searched;       // every candidate, in order
    nlohmann::json manifest;                 // build-info.json, or null
    std::string indexSha256;                 // hash of the index.html actually served
};

/// Directory containing the running executable (/proc/self/exe on Linux).
std::filesystem::path ExecutableDirectory();

/// Resolve the UI bundle. `explicitPath` is a configured theme path (dist or
/// its parent), `devUiPath` the compile-time source directory of the UI app.
UiResolution ResolveUiBundle(const std::string& explicitPath, const std::string& devUiPath);

/// Process-wide record of the bundle being served (set once at startup).
void SetActiveUiResolution(const UiResolution& resolution);
const UiResolution& ActiveUiResolution();

/// SHA-256 of a file as lowercase hex; empty string when unreadable.
std::string Sha256File(const std::filesystem::path& file);

/// JSON describing native and UI identity, and whether they agree.
nlohmann::json BuildIdentityJson();

/// Self-contained HTML page explaining a startup failure (escaped text).
std::string ErrorPageHtml(const std::string& title, const std::string& message,
                          const std::string& details = {});

/// The same page as a data: URL, for a window that cannot use the server.
std::string ErrorPageDataUrl(const std::string& title, const std::string& message);

/// Page served at "/" when no UI bundle was found, listing searched paths.
std::string MissingUiPageHtml();

/// Short human-readable warning when the served UI is not from this build,
/// or an empty string when it matches.
std::string UiIdentityWarning();

} // namespace SZM::WebViewer
