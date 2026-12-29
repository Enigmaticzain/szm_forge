#include "ReactUIManager.hpp"
#include <iostream>
#include <filesystem>
#include <csignal>
#include <cstdlib>
#include <string>
#include <unistd.h>
#include <sys/socket.h>
#include <sys/wait.h>
#include <netinet/in.h>
#include <arpa/inet.h>
#include <thread>
#include <chrono>

namespace SZM::WebViewer {

bool ReactUIManager::Initialize(const std::string& uiPath) {
    try {
        m_UIPath = uiPath;
        
        // Check if React app exists
        std::string packageJsonPath = m_UIPath + "/package.json";
        if (!std::filesystem::exists(packageJsonPath)) {
            std::cerr << "[ReactUIManager] React app not found at " << uiPath << "\n";
            return false;
        }

        // Check if node_modules exists, if not run npm install
        std::string nodeModulesPath = m_UIPath + "/node_modules";
        if (!std::filesystem::exists(nodeModulesPath)) {
            std::cout << "[ReactUIManager] Installing dependencies...\n";
            
            // Run npm install
            std::string installCmd = "cd \"" + m_UIPath + "\" && npm install";
            int installResult = system(installCmd.c_str());
            
            if (installResult != 0) {
                std::cerr << "[ReactUIManager] Failed to install dependencies\n";
                return false;
            }
        }

        m_BuildPath = m_UIPath + "/dist";
        m_Available = true;
        
        std::cout << "[ReactUIManager] Initialized successfully\n";
        std::cout << "[ReactUIManager] UI path: " << m_UIPath << "\n";
        std::cout << "[ReactUIManager] Build path: " << m_BuildPath << "\n";
        
        return true;
    }
    catch (const std::exception& e) {
        std::cerr << "[ReactUIManager] Initialization failed: " << e.what() << "\n";
        return false;
    }
}

bool ReactUIManager::Build() {
    if (!m_Available) {
        std::cerr << "[ReactUIManager] Not initialized\n";
        return false;
    }

    try {
        std::string indexHtmlPath = m_BuildPath + "/index.html";
        if (std::filesystem::exists(indexHtmlPath)) {
            std::cout << "[ReactUIManager] Build already exists. Skipping build step for faster startup.\n";
            return true;
        }

        std::cout << "[ReactUIManager] Building React UI...\n";
        
        // Run npm run build
        std::string buildCmd = "cd \"" + m_UIPath + "\" && npm run build";
        int buildResult = system(buildCmd.c_str());
        
        if (buildResult != 0) {
            std::cerr << "[ReactUIManager] Build failed\n";
            return false;
        }

        // Verify build output
        if (!std::filesystem::exists(indexHtmlPath)) {
            std::cerr << "[ReactUIManager] Build output not found\n";
            return false;
        }

        std::cout << "[ReactUIManager] Build successful\n";
        return true;
    }
    catch (const std::exception& e) {
        std::cerr << "[ReactUIManager] Build failed: " << e.what() << "\n";
        return false;
    }
}

bool ReactUIManager::StartDevServer() {
    if (!m_Available) {
        std::cerr << "[ReactUIManager] Not initialized\n";
        return false;
    }

    if (m_DevServerRunning) {
        std::cout << "[ReactUIManager] Dev server already running\n";
        return true;
    }

    // Missing frontend / broken install must fail before forking: a
    // child that execs nothing would otherwise be reported as started.
    const std::filesystem::path viteBin =
        std::filesystem::path(m_UIPath) / "node_modules" / ".bin" / "vite";
    if (!std::filesystem::exists(viteBin) ||
        !std::filesystem::is_regular_file(viteBin)) {
        std::cerr << "[ReactUIManager] Vite not installed at " << viteBin << "\n";
        return false;
    }
    // Busy port / unrelated server already answering on 5173: refuse
    // rather than claim success against a server we did not start.
    if (ProbeDevServer()) {
        std::cerr << "[ReactUIManager] Port 5173 already serves an application; "
                     "not starting a second dev server\n";
        return false;
    }

    try {
        std::cout << "[ReactUIManager] Starting dev server...\n";

        // Fork and run Vite in the background
        pid_t pid = fork();

        if (pid == 0) {
            // Child process. Become Vite itself (what "npm run dev" runs), so
            // StopDevServer can signal exactly this PID. It stays in our process
            // group, so Ctrl+C in the terminal still stops it.
            // Pin the port the native window will load; vite.config.ts alone
            // would choose 3000 (and silently move if it is busy).
            if (chdir(m_UIPath.c_str()) == 0) {
                execl(viteBin.c_str(), "vite", "--port", "5173", "--strictPort",
                      "--host", "127.0.0.1", nullptr);
            }
            _exit(127);
        } else if (pid > 0) {
            std::cout << "[ReactUIManager] Waiting for Vite dev server at " << m_UIURL << "...\n";
            if (!WaitForDevServer(pid)) {
                std::cerr << "[ReactUIManager] Dev server readiness failed\n";
                return false;
            }
            m_DevServerPid = pid;
            m_DevServerRunning = true;
            std::cout << "[ReactUIManager] Dev server started on " << m_UIURL << "\n";
            return true;
        } else {
            std::cerr << "[ReactUIManager] Failed to fork process\n";
            return false;
        }
    }
    catch (const std::exception& e) {
        std::cerr << "[ReactUIManager] Failed to start dev server: " << e.what() << "\n";
        return false;
    }
}

bool ReactUIManager::ProbeDevServer() {
    int fd = ::socket(AF_INET, SOCK_STREAM, 0);
    if (fd < 0) return false;
    timeval timeout{};
    timeout.tv_sec = 0;
    timeout.tv_usec = 500000;
    ::setsockopt(fd, SOL_SOCKET, SO_RCVTIMEO, &timeout, sizeof(timeout));
    ::setsockopt(fd, SOL_SOCKET, SO_SNDTIMEO, &timeout, sizeof(timeout));
    sockaddr_in addr{};
    addr.sin_family = AF_INET;
    addr.sin_port = htons(5173);
    addr.sin_addr.s_addr = inet_addr("127.0.0.1");
    if (::connect(fd, reinterpret_cast<sockaddr*>(&addr), sizeof(addr)) != 0) {
        ::close(fd);
        return false;
    }
    const char* request = "GET / HTTP/1.0\r\nHost: 127.0.0.1:5173\r\nConnection: close\r\n\r\n";
    if (::send(fd, request, std::string(request).size(), 0) < 0) {
        ::close(fd);
        return false;
    }
    std::string response;
    char buffer[4096];
    ssize_t n;
    while ((n = ::recv(fd, buffer, sizeof(buffer), 0)) > 0) {
        response.append(buffer, static_cast<size_t>(n));
        if (response.size() >= 16384) break;
    }
    ::close(fd);
    // Readiness = HTTP 200 *and* this application's identity. A live
    // process serving another page (or an empty / error page) fails.
    return response.rfind("HTTP/1.", 0) == 0 &&
           response.find(" 200 ") != std::string::npos &&
           response.find("<title>SZM Forge</title>") != std::string::npos &&
           response.find("<div id=\"root\">") != std::string::npos;
}

bool ReactUIManager::WaitForDevServer(pid_t pid) {
    int timeoutSeconds = 30;
    if (const char* env = std::getenv("SZM_UI_DEV_TIMEOUT_SECONDS")) {
        try {
            timeoutSeconds = std::stoi(env);
        } catch (...) {
            timeoutSeconds = 30;
        }
    }
    if (timeoutSeconds < 1) timeoutSeconds = 1;
    if (timeoutSeconds > 120) timeoutSeconds = 120;
    const auto deadline = std::chrono::steady_clock::now() +
                          std::chrono::seconds(timeoutSeconds);
    while (std::chrono::steady_clock::now() < deadline) {
        int status = 0;
        pid_t reaped = ::waitpid(pid, &status, WNOHANG);
        if (reaped == pid) {
            // Early termination: busy port, broken install, crash.
            std::cerr << "[ReactUIManager] Dev server exited during startup "
                      << "(status " << status << ")\n";
            return false;
        }
        if (reaped < 0) return false;
        if (ProbeDevServer()) return true;
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
    }
    std::cerr << "[ReactUIManager] Dev server did not become ready within "
              << timeoutSeconds << "s\n";
    TerminateDevServer(pid);
    return false;
}

void ReactUIManager::TerminateDevServer(pid_t pid) {
    if (pid <= 0) return;
    // Signal exactly this PID, never processes by name.
    ::kill(pid, SIGTERM);
    for (int i = 0; i < 50; ++i) {
        int status = 0;
        pid_t reaped = ::waitpid(pid, &status, WNOHANG);
        if (reaped == pid || reaped < 0) return;
        std::this_thread::sleep_for(std::chrono::milliseconds(100));
    }
    ::kill(pid, SIGKILL);
    int status = 0;
    ::waitpid(pid, &status, 0);
}

void ReactUIManager::StopDevServer() {
    if (!m_DevServerRunning || m_DevServerPid <= 0) {
        m_DevServerPid = -1;
        m_DevServerRunning = false;
        return;
    }
    try {
        TerminateDevServer(m_DevServerPid);
        m_DevServerPid = -1;
        m_DevServerRunning = false;
        std::cout << "[ReactUIManager] Dev server stopped\n";
    }
    catch (const std::exception& e) {
        std::cerr << "[ReactUIManager] Error stopping dev server: " << e.what() << "\n";
    }
}

ReactUIManager& ReactUIManager::GetInstance() {
    static ReactUIManager instance;
    return instance;
}

} // namespace SZM::WebViewer
