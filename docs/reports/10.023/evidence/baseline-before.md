# Baseline reproduction — 10.023 (before any edit)
Date: 2026-12-18 (UTC)
Base: 1f637b3bcbd6ff347fdfca6ea4f142bb3523fcd5 (origin/main head at dispatch)
Branch: arena/624c6428-szm-forge (clean worktree at start)

## 1. Missing behavior: no identity CLI exists
$ python3 -B scripts/verify_workshop_identity.py --help
python3: can't open file '/home/user/szm_forge/scripts/verify_workshop_identity.py': [Errno 2] No such file or directory
exit=0

## 2. No manifest or build-id mechanism anywhere in the packaging path
$ grep -rn 'identity/manifest\|SZM_BUILD_ID' scripts .github src CMakeLists.txt (no matches)

## 3. Served content path is compile-time only (active caller trace)
  src/Core/Application.cpp:179:    std::string reactUIPath = config.ThemePath.empty() ? std::string(SZM_REACT_UI_PATH) : config.ThemePath;
  src/Core/Application.cpp:181:    WebAPI::APIManager::GetInstance().Initialize(8000, reactUIPath + "/dist");
  src/WebAPI/FastAPIBridge.cpp:2043:            g_Server->set_mount_point("/", uiDistPath);
  src/WebViewer/CMakeLists.txt:33:set(SZM_REACT_UI_PATH "${CMAKE_SOURCE_DIR}/new ui")
  src/WebViewer/CMakeLists.txt:34:target_compile_definitions(SZM_WebViewer_Module PUBLIC SZM_REACT_UI_PATH="${SZM_REACT_UI_PATH}")
