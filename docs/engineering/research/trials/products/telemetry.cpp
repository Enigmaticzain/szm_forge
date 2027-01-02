// Run only against a reviewed checkout. No files, real sensor or device required.
#include "DigitalTwin/SensorTelemetry.hpp"
#include <iostream>
#include <limits>
int main() {
    auto &t = SZM::SensorTelemetry::GetInstance();
    t.Initialize();
    if (!t.CreateStream("motor-A", "rig")) return 2;
    t.PushData("motor-A", "T", 12, 320);
    t.PushData("motor-A", "T", 7, 310);
    const auto latest = t.GetLatestValue("motor-A", "T");
    t.PushData("motor-A", "T", 12, 321);
    const auto tied = t.GetLatestValue("motor-A", "T");
    t.PushData("motor-A", "T", 13, std::numeric_limits<double>::infinity());
    auto points = t.QueryByTimeRange("motor-A", 0, 15);
    if (points.empty()) return 3;
    std::cout << "sample " << latest << " " << tied << " "
              << points.front().timestamp << " " << points.size() << "\n";
    t.Shutdown();
}
