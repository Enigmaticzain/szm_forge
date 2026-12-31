#include "VisionSystem.hpp"

#include <algorithm>
#include <chrono>
#include <stdexcept>

namespace SZM::AI::Vision {
namespace {

constexpr const char* kVisionUnavailable =
    "AI vision capture, detection, and OCR are unavailable: no validated vision provider is configured.";

[[noreturn]] void ThrowVisionUnavailable() {
    throw std::runtime_error(kVisionUnavailable);
}

} // namespace

VisionSystem::~VisionSystem() {
    StopRecording();
}

VisionSystem& VisionSystem::GetInstance() {
    static VisionSystem instance;
    return instance;
}

void VisionSystem::Initialize() {
    m_IsInitialized = true;
    m_Config.enable_element_detection = false;
    m_Config.enable_ocr = false;
}

void VisionSystem::Shutdown() {
    StopRecording();
    ClearCache();
    m_IsInitialized = false;
}

ScreenCapture VisionSystem::CaptureScreen(int) { ThrowVisionUnavailable(); }
ScreenCapture VisionSystem::CaptureRegion(const cv::Rect&, int) { ThrowVisionUnavailable(); }
ScreenCapture VisionSystem::CaptureWindow(const std::string&) { ThrowVisionUnavailable(); }
std::vector<ScreenCapture> VisionSystem::CaptureAllMonitors() { ThrowVisionUnavailable(); }

std::vector<VisualElement> VisionSystem::DetectElements(const cv::Mat&) { ThrowVisionUnavailable(); }
std::vector<VisualElement> VisionSystem::DetectClickableElements(const cv::Mat&) { ThrowVisionUnavailable(); }
VisualElement* VisionSystem::FindElementByLabel(const std::string&, const cv::Mat&) { ThrowVisionUnavailable(); }
VisualElement* VisionSystem::FindElementAtPosition(const cv::Point&, const cv::Mat&) { ThrowVisionUnavailable(); }

json VisionSystem::AnalyzeScreenContent(const cv::Mat&) {
    return json{
        {"status", "unavailable"},
        {"error", kVisionUnavailable},
        {"detected_elements", json::array()},
        {"text", nullptr},
        {"ui_framework", json::array()}
    };
}

std::vector<std::string> VisionSystem::DetectUIFramework(const cv::Mat&) { ThrowVisionUnavailable(); }
std::string VisionSystem::DescribeScreen(const cv::Mat&) { return std::string("Unavailable: ") + kVisionUnavailable; }
std::vector<ImageRegion> VisionSystem::SegmentScreen(const cv::Mat&) { ThrowVisionUnavailable(); }

std::string VisionSystem::ExtractText(const cv::Mat&) { ThrowVisionUnavailable(); }
std::string VisionSystem::ExtractTextFromRegion(const cv::Mat&, const cv::Rect&) { ThrowVisionUnavailable(); }
std::map<std::string, cv::Rect> VisionSystem::ExtractTextWithPositions(const cv::Mat&) { ThrowVisionUnavailable(); }

// Deterministic image calculations are independent of AI detection and remain available.
float VisionSystem::CompareFrames(const cv::Mat& frame1, const cv::Mat& frame2) {
    if (frame1.size() != frame2.size() || frame1.empty() || frame2.empty()) return 0.0f;
    cv::Mat gray1, gray2;
    cv::cvtColor(frame1, gray1, cv::COLOR_BGR2GRAY);
    cv::cvtColor(frame2, gray2, cv::COLOR_BGR2GRAY);
    cv::Mat diff;
    cv::absdiff(gray1, gray2, diff);
    const double diffSum = cv::sum(diff)[0];
    const double maxDiff = 255.0 * frame1.cols * frame1.rows;
    if (maxDiff <= 0.0) return 0.0f;
    return 1.0f - static_cast<float>(diffSum / maxDiff);
}

std::vector<cv::Rect> VisionSystem::FindChangedRegions(const cv::Mat& before, const cv::Mat& after) {
    std::vector<cv::Rect> changes;
    if (before.size() != after.size() || before.empty() || after.empty()) return changes;
    cv::Mat gray1, gray2, diff;
    cv::cvtColor(before, gray1, cv::COLOR_BGR2GRAY);
    cv::cvtColor(after, gray2, cv::COLOR_BGR2GRAY);
    cv::absdiff(gray1, gray2, diff);
    cv::threshold(diff, diff, 30, 255, cv::THRESH_BINARY);
    std::vector<std::vector<cv::Point>> contours;
    cv::findContours(diff, contours, cv::RETR_EXTERNAL, cv::CHAIN_APPROX_SIMPLE);
    for (const auto& contour : contours) {
        const cv::Rect bbox = cv::boundingRect(contour);
        if (bbox.area() > 100) changes.push_back(bbox);
    }
    return changes;
}

bool VisionSystem::IsScreenStatic(const cv::Mat& frame, float threshold) {
    static cv::Mat lastFrame;
    static bool firstCall = true;
    if (firstCall) {
        lastFrame = frame.clone();
        firstCall = false;
        return true;
    }
    const float similarity = CompareFrames(lastFrame, frame);
    lastFrame = frame.clone();
    return similarity >= threshold;
}

void VisionSystem::StartRecording(const std::string& outputPath) {
    if (m_IsRecording) return;
    if (outputPath.empty()) throw std::invalid_argument("Recording output path must not be empty");
    m_RecordingPath = outputPath;
    const cv::Size frameSize(m_Config.capture_width, m_Config.capture_height);
    m_VideoWriter = new cv::VideoWriter(
        outputPath, cv::VideoWriter::fourcc('M', 'J', 'P', 'G'), m_Config.fps, frameSize);
    m_IsRecording = m_VideoWriter->isOpened();
    if (!m_IsRecording) {
        delete m_VideoWriter;
        m_VideoWriter = nullptr;
    }
}

void VisionSystem::StopRecording() {
    if (m_VideoWriter) {
        m_VideoWriter->release();
        delete m_VideoWriter;
        m_VideoWriter = nullptr;
    }
    m_IsRecording = false;
}

void VisionSystem::AddFrameToRecording(const cv::Mat& frame) {
    if (m_IsRecording && m_VideoWriter) m_VideoWriter->write(frame);
}

void VisionSystem::SetConfig(const CaptureConfig& config) { m_Config = config; }

void VisionSystem::CacheCapture(const ScreenCapture& capture) {
    m_CaptureCache.push_back(capture);
}

ScreenCapture VisionSystem::GetCachedCapture(const std::string& id) {
    for (auto it = m_CaptureCache.rbegin(); it != m_CaptureCache.rend(); ++it) {
        if (it->id == id) return *it;
    }
    return ScreenCapture{};
}

void VisionSystem::ClearCache() { m_CaptureCache.clear(); }

std::vector<ScreenCapture> VisionSystem::GetRecentCaptures(int count) {
    std::vector<ScreenCapture> recent;
    const int start = std::max(0, static_cast<int>(m_CaptureCache.size()) - count);
    for (int i = start; i < static_cast<int>(m_CaptureCache.size()); ++i) {
        recent.push_back(m_CaptureCache[i]);
    }
    return recent;
}

} // namespace SZM::AI::Vision
