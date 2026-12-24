#include "SensorTelemetry.hpp"
#include <iostream>
#include <fstream>
#include <cmath>
#include <numeric>
#include <sstream>
#include <nlohmann/json.hpp>

namespace SZM {

namespace {
bool ValidPoint(const SensorDataPoint& point) {
    return !point.sensorType.empty() && point.timestamp >= 0 &&
           std::isfinite(point.timestamp) && std::isfinite(point.value);
}

bool Earlier(const SensorDataPoint& a, const SensorDataPoint& b) {
    return a.timestamp < b.timestamp;
}

nlohmann::json EncodeStream(const TelemetryStream& stream, bool panel) {
    // The historical native disk projection is shared with Python. Keep
    // that wire shape while using the same lossless point encoder for both.
    auto points = nlohmann::json::array();
    for (const auto& point : stream.history) {
        points.push_back({{"timestamp", point.timestamp}, {"sensorType", point.sensorType},
                          {"value", point.value}});
    }
    nlohmann::json result{{"streamId", stream.streamId}, {"assetUUID", stream.assetUUID}};
    if (panel) {
        result["formatVersion"] = 1;
        result["timeUnit"] = "s";
        result["pointCount"] = points.size();
    }
    result[panel ? "dataPoints" : "data"] = std::move(points);
    return result;
}
} // namespace

void SensorTelemetry::Initialize() {
    std::lock_guard<std::mutex> lock(m_Mutex);
    if (m_IsInitialized) return;
    std::cout << "[SensorTelemetry] Initializing telemetry ingestion engine...\n";
    m_IsInitialized = true;
}

void SensorTelemetry::Shutdown() {
    std::lock_guard<std::mutex> lock(m_Mutex);
    if (!m_IsInitialized) return;
    std::cout << "[SensorTelemetry] Shutting down telemetry engine...\n";
    m_Streams.clear();
    m_DataCallbacks.clear();
    m_IsInitialized = false;
}

bool SensorTelemetry::CreateStreamUnlocked(const std::string& streamId, const std::string& assetUUID) {
    if (streamId.empty() || assetUUID.empty()) return false;
    if (m_Streams.find(streamId) != m_Streams.end()) {
        std::cerr << "[SensorTelemetry] Stream ID already exists: " << streamId << "\n";
        return false;
    }

    TelemetryStream stream;
    stream.streamId = streamId;
    stream.assetUUID = assetUUID;
    stream.currentAverage = 0.0;

    m_Streams[streamId] = stream;
    std::cout << "[SensorTelemetry] Created stream " << streamId << " for asset " << assetUUID << "\n";
    return true;
}

bool SensorTelemetry::CreateStream(const std::string& streamId, const std::string& assetUUID) {
    std::lock_guard<std::mutex> lock(m_Mutex);
    return CreateStreamUnlocked(streamId, assetUUID);
}

bool SensorTelemetry::DeleteStream(const std::string& streamId) {
    std::lock_guard<std::mutex> lock(m_Mutex);
    auto it = m_Streams.find(streamId);
    if (it != m_Streams.end()) {
        m_Streams.erase(it);
        std::cout << "[SensorTelemetry] Deleted stream " << streamId << "\n";
        return true;
    }
    return false;
}

std::optional<SensorDataPoint> SensorTelemetry::PushDataUnlocked(const std::string& streamId,
                                                                 const std::string& sensorType,
                                                                 double timestamp,
                                                                 double value) {
    auto it = m_Streams.find(streamId);
    if (it == m_Streams.end()) {
        return std::nullopt;
    }

    SensorDataPoint point{timestamp, sensorType, value};
    if (!ValidPoint(point)) return std::nullopt;
    AppendPoint(it->second, point);
    return point;
}

void SensorTelemetry::AppendPoint(TelemetryStream& stream, const SensorDataPoint& point) {
    const auto& sensorType = point.sensorType;
    stream.history.push_back(point);

    // Simple rolling average over the last 10 points of the same type
    double sum = 0.0;
    int count = 0;
    int maxPoints = 10;
    int startIdx = std::max(0, static_cast<int>(stream.history.size()) - maxPoints);

    for (size_t i = startIdx; i < stream.history.size(); ++i) {
        if (stream.history[i].sensorType == sensorType) {
            sum += stream.history[i].value;
            count++;
        }
    }

    if (count > 0) {
        stream.currentAverage = sum / count;
    }

    PruneHistory(stream);
}

void SensorTelemetry::PushData(const std::string& streamId, const std::string& sensorType, double timestamp, double value) {
    std::optional<SensorDataPoint> pushed;
    {
        std::lock_guard<std::mutex> lock(m_Mutex);
        pushed = PushDataUnlocked(streamId, sensorType, timestamp, value);
    }
    if (pushed.has_value()) {
        NotifyDataArrival(streamId, *pushed);
    }
}

const SensorDataPoint* SensorTelemetry::LatestPointUnlocked(const TelemetryStream& stream,
                                                           const std::string& sensorType) const {
    const SensorDataPoint* latest = nullptr;
    for (const auto& point : stream.history) {
        if (point.sensorType == sensorType && (!latest || point.timestamp >= latest->timestamp)) {
            latest = &point;
        }
    }
    return latest;
}

double SensorTelemetry::GetLatestValue(const std::string& streamId, const std::string& sensorType) const {
    std::lock_guard<std::mutex> lock(m_Mutex);
    auto it = m_Streams.find(streamId);
    if (it != m_Streams.end()) {
        if (const auto* point = LatestPointUnlocked(it->second, sensorType)) return point->value;
    }
    return 0.0;
}

std::vector<SensorDataPoint> SensorTelemetry::QueryByTimeRange(const std::string& streamId, 
                                                                double startTime, double endTime) const {
    std::lock_guard<std::mutex> lock(m_Mutex);
    std::vector<SensorDataPoint> result;
    auto it = m_Streams.find(streamId);
    if (it != m_Streams.end()) {
        for (const auto& point : it->second.history) {
            if (point.timestamp >= startTime && point.timestamp <= endTime) {
                result.push_back(point);
            }
        }
    }
    std::stable_sort(result.begin(), result.end(), Earlier);
    return result;
}

TelemetryStatistics SensorTelemetry::GetStatistics(const std::string& streamId, 
                                                    const std::string& sensorType,
                                                    double timeWindowSeconds) const {
    std::lock_guard<std::mutex> lock(m_Mutex);
    TelemetryStatistics stats;
    auto it = m_Streams.find(streamId);
    if (it == m_Streams.end()) return stats;

    std::vector<double> values;
    double currentTime = 0.0;
    
    // Anchor to the stream clock, matching the time-ordered plot query.
    const auto& history = it->second.history;
    if (timeWindowSeconds > 0 && !history.empty()) {
        currentTime = std::max_element(history.begin(), history.end(), Earlier)->timestamp;
    }

    double startTime = (timeWindowSeconds > 0) ? (currentTime - timeWindowSeconds) : 0.0;

    for (const auto& point : it->second.history) {
        if (point.sensorType == sensorType && point.timestamp >= startTime) {
            values.push_back(point.value);
        }
    }

    if (!values.empty()) {
        stats.count = values.size();
        stats.min = *std::min_element(values.begin(), values.end());
        stats.max = *std::max_element(values.begin(), values.end());
        stats.average = std::accumulate(values.begin(), values.end(), 0.0) / values.size();
        
        // Calculate standard deviation
        double sumSquaredDiff = 0.0;
        for (double val : values) {
            double diff = val - stats.average;
            sumSquaredDiff += diff * diff;
        }
        stats.stdDev = std::sqrt(sumSquaredDiff / values.size());
    }

    return stats;
}

void SensorTelemetry::SetAlertThreshold(const std::string& streamId, const AlertThreshold& threshold) {
    std::lock_guard<std::mutex> lock(m_Mutex);
    auto it = m_Streams.find(streamId);
    if (it != m_Streams.end()) {
        it->second.thresholds[threshold.sensorType] = threshold;
        std::cout << "[SensorTelemetry] Alert threshold set for " << threshold.sensorType 
                  << " in stream " << streamId << "\n";
    }
}

bool SensorTelemetry::CheckAlerts(const std::string& streamId) const {
    std::lock_guard<std::mutex> lock(m_Mutex);
    auto it = m_Streams.find(streamId);
    if (it == m_Streams.end()) return false;

    for (const auto& [sensorType, threshold] : it->second.thresholds) {
        const auto* latest = LatestPointUnlocked(it->second, sensorType);
        if (latest && (latest->value < threshold.criticalLow || latest->value > threshold.criticalHigh)) {
            return true;
        }
    }
    return false;
}

std::string SensorTelemetry::ExportToJSON(const std::string& streamId) const {
    std::lock_guard<std::mutex> lock(m_Mutex);
    auto it = m_Streams.find(streamId);
    if (it == m_Streams.end()) return "{}";

    return EncodeStream(it->second, true).dump(2);
}

std::string SensorTelemetry::ExportToCSV(const std::string& streamId) const {
    std::lock_guard<std::mutex> lock(m_Mutex);
    auto it = m_Streams.find(streamId);
    if (it == m_Streams.end()) return "";

    std::ostringstream csv;
    csv << "timestamp,sensorType,value\n";
    
    for (const auto& point : it->second.history) {
        csv << point.timestamp << "," << point.sensorType << "," << point.value << "\n";
    }
    
    return csv.str();
}

bool SensorTelemetry::ImportFromJSON(const std::string& jsonData) {
    std::vector<std::pair<std::string, SensorDataPoint>> arrivals;
    try {
        auto records = nlohmann::json::parse(jsonData);
        if (records.is_object()) records = nlohmann::json::array({std::move(records)});
        if (!records.is_array()) return false;

        // Keep imports append-only. Check the whole batch, including repeated
        // identities within it, before changing history or notifying consumers.
        std::lock_guard<std::mutex> lock(m_Mutex);
        std::unordered_map<std::string, TelemetryStream> staged;
        for (const auto& record : records) {
            const auto id = record.at("streamId").get<std::string>();
            const auto asset = record.at("assetUUID").get<std::string>();
            const bool panel = record.contains("dataPoints");
            if (id.empty() || asset.empty() || panel == record.contains("data")) return false;
            const auto& points = record.at(panel ? "dataPoints" : "data");
            if (!points.is_array()) return false;
            // Accept bare disk and legacy panel records. Refuse unknown
            // metadata rather than losing units, quality or provenance.
            if (record.contains("formatVersion")) {
                if (record.size() != 6 || record.at("formatVersion") != 1 ||
                    record.at("timeUnit") != "s" || record.at("pointCount") != points.size()) return false;
            } else if (record.size() != 3) {
                return false;
            }

            auto [it, fresh] = staged.try_emplace(id);
            auto& stream = it->second;
            if (fresh) {
                if (const auto live = m_Streams.find(id); live != m_Streams.end()) {
                    stream = live->second;
                } else {
                    stream.streamId = id;
                    stream.assetUUID = asset;
                }
            }
            if (stream.assetUUID != asset || stream.history.size() + points.size() > stream.maxHistorySize)
                return false;

            for (const auto& row : points) {
                if (row.size() != 3 || !row.at("timestamp").is_number() || !row.at("value").is_number())
                    return false;
                SensorDataPoint point{row.at("timestamp").get<double>(),
                                      row.at("sensorType").get<std::string>(),
                                      row.at("value").get<double>()};
                if (!ValidPoint(point)) return false;
                AppendPoint(stream, point);
                arrivals.emplace_back(id, std::move(point));
            }
        }
        for (auto& [id, stream] : staged) {
            m_Streams.insert_or_assign(id, std::move(stream));
        }
    } catch (const nlohmann::json::exception&) {
        return false;
    }
    for (const auto& [id, point] : arrivals) NotifyDataArrival(id, point);
    return true;
}

bool SensorTelemetry::SaveToDisk(const std::string& filePath) {
    try {
        nlohmann::json outArr = nlohmann::json::array();
        {
            std::lock_guard<std::mutex> lock(m_Mutex);
            for (const auto& [streamId, stream] : m_Streams) {
                outArr.push_back(EncodeStream(stream, false));
            }
        }

        const auto serialized = outArr.dump(2);
        std::ofstream file(filePath);
        if (!file.is_open()) return false;
        file << serialized;
        file.close();
        if (!file) return false;
        std::cout << "[SensorTelemetry] Saved telemetry to " << filePath << "\n";
        return true;
    } catch (...) {
        std::cerr << "[SensorTelemetry] Failed to save telemetry to " << filePath << "\n";
        return false;
    }
}

bool SensorTelemetry::LoadFromDisk(const std::string& filePath) {
    try {
        std::ifstream file(filePath);
        if (!file.is_open()) return false;

        std::stringstream buffer;
        buffer << file.rdbuf();
        file.close();

        return ImportFromJSON(buffer.str());
    } catch (...) {
        std::cerr << "[SensorTelemetry] Failed to load telemetry from " << filePath << "\n";
        return false;
    }
}

void SensorTelemetry::RegisterDataCallback(DataCallback callback) {
    std::lock_guard<std::mutex> lock(m_Mutex);
    m_DataCallbacks.push_back(std::move(callback));
}

void SensorTelemetry::PruneHistory(TelemetryStream& stream) {
    if (stream.history.size() > stream.maxHistorySize) {
        // One point just arrived. Drop the oldest event, including this point
        // if it arrived later than everything inside the retention window.
        stream.history.erase(std::min_element(stream.history.begin(), stream.history.end(), Earlier));
    }
}

void SensorTelemetry::NotifyDataArrival(const std::string& streamId, const SensorDataPoint& point) {
    std::vector<DataCallback> callbacksCopy;
    {
        std::lock_guard<std::mutex> lock(m_Mutex);
        callbacksCopy = m_DataCallbacks;
    }
    for (auto& callback : callbacksCopy) {
        if (callback) {
            callback(streamId, point);
        }
    }
}

} // namespace SZM
