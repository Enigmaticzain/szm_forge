#pragma once

#include <string>
#include <memory>
#include <sys/types.h>

namespace SZM::WebViewer {

    /**
     * @brief Manages the React UI build and serving
     */
    class ReactUIManager {
    public:
        static ReactUIManager& GetInstance();

        /**
         * @brief Initialize React UI manager
         * @param uiPath Path to React app source
         * @return true if successful
         */
        bool Initialize(const std::string& uiPath);

        /**
         * @brief Build React UI for production
         * @return true if build successful
         */
        bool Build();

        /**
         * @brief Start development server
         * @return true if server started
         */
        bool StartDevServer();

        /**
         * @brief Stop development server
         */
        void StopDevServer();

        /**
         * @brief Get path to built UI
         */
        std::string GetBuildPath() const { return m_BuildPath; }

        /**
         * @brief Get React UI URL
         */
        std::string GetUIURL() const { return m_UIURL; }

        /**
         * @brief Check if React UI is available
         */
        bool IsAvailable() const { return m_Available; }

    private:
        ReactUIManager() = default;
        ~ReactUIManager() = default;

        // Bounded readiness probe: true only when 127.0.0.1:5173 answers
        // HTTP 200 with this application's own index (title + root div).
        // A live process, a busy port or another server's page is not
        // readiness. See ReactUIManager.cpp.
        bool ProbeDevServer();
        // Poll until ProbeDevServer() succeeds or the child exits or the
        // deadline passes. Returns false (and reaps the child) on any
        // startup failure, early termination or wrong-server response.
        bool WaitForDevServer(pid_t pid);
        // Signal exactly *pid* (never by name) and reap it.
        void TerminateDevServer(pid_t pid);

        std::string m_UIPath;
        std::string m_BuildPath = "dist";
        std::string m_UIURL = "http://127.0.0.1:5173";
        bool m_Available = false;
        bool m_DevServerRunning = false;
        pid_t m_DevServerPid = -1;
    };

} // namespace SZM::WebViewer
