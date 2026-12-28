// Headless fixture harness for ReactUIManager readiness (cloud, no display).
// Builds: g++ -std=c++20 -I src/WebViewer tests/dev_server/harness.cpp \
//         src/WebViewer/ReactUIManager.cpp -o /tmp/dev_server_harness -pthread
// Usage: dev_server_harness <slow|wrong|exit|busy|decoy|missing>
// Exit 0 = expected behaviour observed; prints one line of evidence.
#define private public
#include "ReactUIManager.hpp"
#undef private
#include <filesystem>
#include <fstream>
#include <iostream>
#include <cstdlib>
#include <unistd.h>
#include <signal.h>
#include <sys/wait.h>
#include <chrono>
#include <thread>

namespace fs = std::filesystem;
using SZM::WebViewer::ReactUIManager;

static void writeFile(const fs::path& p, const std::string& content, bool exec = false) {
    fs::create_directories(p.parent_path());
    std::ofstream out(p); out << content;
    if (exec) fs::permissions(p, fs::perms::owner_all, fs::perm_options::add);
}

static fs::path makeUi(const std::string& mode, const std::string& index) {
    fs::path ui = fs::temp_directory_path() / ("szm-ui-" + mode + "-" + std::to_string(::getpid()));
    fs::remove_all(ui);
    writeFile(ui / "package.json", "{}\n");
    writeFile(ui / "index.html", index);
    std::string script;
    if (mode == "exit") script = "#!/bin/sh\nexit 3\n";
    else if (mode == "slow" || mode == "decoy") script = "#!/bin/sh\nsleep 2\nexec python3 -m http.server 5173 --bind 127.0.0.1\n";
    else script = "#!/bin/sh\nexec python3 -m http.server 5173 --bind 127.0.0.1\n";
    writeFile(ui / "node_modules/.bin/vite", script, true);
    return ui;
}
static const char* SZM_INDEX = "<!doctype html><html><head><title>SZM Forge</title></head><body><div id=\"root\"></div></body></html>\n";
static const char* OTHER_INDEX = "<!doctype html><html><head><title>Other App</title></head><body><p>other</p></body></html>\n";

int main(int argc, char** argv) {
    if (argc < 2) return 2;
    std::string mode = argv[1];
    setenv("SZM_UI_DEV_TIMEOUT_SECONDS", "4", 1);
    if (mode == "missing") {
        fs::path ui = fs::temp_directory_path() / ("szm-ui-missing-" + std::to_string(::getpid()));
        fs::remove_all(ui); writeFile(ui / "package.json", "{}\n");
        ReactUIManager mgr; mgr.m_Available = true; mgr.m_UIPath = ui.string();
        bool ok = mgr.StartDevServer();
        std::cout << "missing-vite start=" << ok << "\n";
        return ok ? 1 : 0;
    }
    if (mode == "busy") {
        fs::path other = fs::temp_directory_path() / ("szm-other-" + std::to_string(::getpid()));
        fs::remove_all(other); writeFile(other / "index.html", OTHER_INDEX);
        std::string cmd = "cd '" + other.string() + "' && exec python3 -m http.server 5173 --bind 127.0.0.1";
        pid_t otherPid = fork();
        if (otherPid == 0) { execl("/bin/bash", "bash", "-c", cmd.c_str(), nullptr); _exit(127); }
        std::this_thread::sleep_for(std::chrono::milliseconds(700));
        fs::path ui = makeUi("busy", SZM_INDEX);
        ReactUIManager mgr; mgr.m_Available = true; mgr.m_UIPath = ui.string();
        bool ok = mgr.StartDevServer();
        std::cout << "busy-port start=" << ok << "\n";
        ::kill(otherPid, SIGTERM); ::waitpid(otherPid, nullptr, 0);
        return ok ? 1 : 0;
    }
    fs::path ui = makeUi(mode, mode == "wrong" ? OTHER_INDEX : SZM_INDEX);
    ReactUIManager mgr; mgr.m_Available = true; mgr.m_UIPath = ui.string();
    auto t0 = std::chrono::steady_clock::now();
    bool ok = mgr.StartDevServer();
    double secs = std::chrono::duration<double>(std::chrono::steady_clock::now() - t0).count();
    if (mode == "slow" || mode == "decoy") {
        std::cout << mode << " start=" << ok << " elapsed=" << secs << "\n";
        if (!ok || secs < 1.5) return 1;  // must have actually waited for the 2s server
        if (mode == "decoy") {
            pid_t decoy = fork();
            if (decoy == 0) { execl("/bin/bash", "bash", "-c", "exec -a vite sleep 30", nullptr); _exit(127); }
            std::this_thread::sleep_for(std::chrono::milliseconds(300));
            mgr.StopDevServer();
            bool decoyAlive = ::kill(decoy, 0) == 0;
            bool serverGone = !mgr.m_DevServerRunning && mgr.m_DevServerPid == -1;
            std::cout << "decoy-alive=" << decoyAlive << " dev-stopped=" << serverGone << "\n";
            if (decoyAlive) ::kill(decoy, SIGKILL);
            ::waitpid(decoy, nullptr, 0);
            return (decoyAlive && serverGone) ? 0 : 1;
        }
        mgr.StopDevServer();
        return 0;
    }
    // wrong / exit: must fail
    std::cout << mode << " start=" << ok << " elapsed=" << secs << "\n";
    if (ok) return 1;
    if (mode == "exit" && secs > 2.0) return 1;  // early exit must be detected promptly
    return 0;
}
