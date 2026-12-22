#include "Mechanical/Json.hpp"

namespace SZM::Mechanical::json_io {

using nlohmann::json;

namespace {

json VecToJson(const Vec3& v) { return json::array({v.x, v.y, v.z}); }

json InertiaToJson(const std::array<double, 6>& inertia) {
    return json{{"Ixx", inertia[0]}, {"Iyy", inertia[1]}, {"Izz", inertia[2]},
                {"Ixy", inertia[3]}, {"Ixz", inertia[4]}, {"Iyz", inertia[5]}};
}

json OptionalToJson(const std::optional<double>& value) {
    if (!value.has_value()) return nullptr;
    return *value;
}

}  // namespace

json ToJson(const Tolerance& tolerance) {
    return json{
        {"nominal", tolerance.nominal},
        {"upper", tolerance.upper},
        {"lower", tolerance.lower},
        {"min", tolerance.Min()},
        {"max", tolerance.Max()},
        {"declared", tolerance.HasDeclaredLimits()},
    };
}

json ToJson(const Frame& frame) {
    return json{{"origin", VecToJson(frame.origin)},
                {"axis", VecToJson(frame.axis)},
                {"refDir", VecToJson(frame.refDir)}};
}

json ToJson(const Limits& limits) {
    return json{
        {"maxSpeedRpm", OptionalToJson(limits.maxSpeedRpm)},
        {"maxTorqueNm", OptionalToJson(limits.maxTorqueNm)},
        {"maxRadialLoadN", OptionalToJson(limits.maxRadialLoadN)},
        {"maxAxialLoadN", OptionalToJson(limits.maxAxialLoadN)},
        {"maxTemperatureC", OptionalToJson(limits.maxTemperatureC)},
        {"note", limits.note},
    };
}

json ToJson(const Port& port) {
    json attributes = json::object();
    for (const auto& [key, value] : port.attributes) attributes[key] = value;

    json payload = {
        {"id", port.id},
        {"kind", ToString(port.kind)},
        {"gender", ToString(port.gender)},
        {"frame", ToJson(port.frame)},
        {"size", ToJson(port.size)},
        {"count", port.count},
        {"module", port.module},
        {"pressureAngleRad", port.pressureAngleRad},
        {"helixAngleRad", port.helixAngleRad},
        {"attributes", attributes},
        {"reference", port.reference},
        {"limits", ToJson(port.limits)},
        {"notes", port.notes},
    };
    if (port.kind == PortKind::GearMesh && port.count > 0 && port.module > 0.0) {
        payload["derived"] = json{
            {"referenceDiameter", geometry::GearReferenceDiameter(port.module, port.count,
                                                                  port.helixAngleRad)},
            {"baseDiameter",
             geometry::GearBaseDiameter(
                 geometry::GearReferenceDiameter(port.module, port.count, port.helixAngleRad),
                 port.pressureAngleRad)},
            {"tipDiameter",
             geometry::GearTipDiameter(port.module, port.count, port.helixAngleRad)},
            {"rootDiameter",
             geometry::GearRootDiameter(port.module, port.count, port.helixAngleRad)},
        };
    }
    return payload;
}

json ToJson(const MassProperty& mass) {
    return json{
        {"massKg", mass.massKg},
        {"centerOfMass", VecToJson(mass.centerOfMass)},
        {"inertia", InertiaToJson(mass.inertia)},
        {"provenance", ToString(mass.provenance)},
        {"method", mass.method},
    };
}

json ToJson(const SourceRef& source) {
    return json{
        {"key", source.key},
        {"title", source.title},
        {"url", source.url},
        {"checkedDate", source.checkedDate},
        {"notes", source.notes},
    };
}

json ToJson(const PartDefinition& part) {
    json parameters = json::object();
    for (const auto& [key, value] : part.parameters) parameters[key] = value;

    json ports = json::array();
    for (const auto& port : part.ports) ports.push_back(ToJson(port));

    json datums = json::array();
    for (const auto& datum : part.datums) {
        datums.push_back(json{{"id", datum.id},
                              {"purpose", datum.purpose},
                              {"frame", ToJson(datum.frame)}});
    }

    json mass = nullptr;
    if (part.mass.has_value()) mass = ToJson(*part.mass);

    return json{
        {"partId", part.partId},
        {"name", part.name},
        {"category", part.category},
        {"standard", part.standard},
        {"revision", part.revision},
        {"sourceKey", part.sourceKey},
        {"parameters", parameters},
        {"ports", ports},
        {"datums", datums},
        {"mass", mass},
        {"unsupported", part.unsupported},
        {"notes", part.notes},
    };
}

json ToJson(const CompatibilityResult& result) {
    json issues = json::array();
    for (const auto& issue : result.issues) {
        issues.push_back(json{{"code", issue.code}, {"detail", issue.detail}});
    }
    return json{
        {"verdict", ToString(result.verdict)},
        {"fitClass", ToString(result.fitClass)},
        {"minClearance", result.minClearance},
        {"maxClearance", result.maxClearance},
        {"centreDistance", result.centreDistance},
        {"issues", issues},
        {"notes", result.notes},
    };
}

json CatalogueToJson() {
    json sources = json::array();
    for (const auto& [key, source] : LibrarySources()) {
        json entry = ToJson(source);
        entry["key"] = key;
        sources.push_back(std::move(entry));
    }

    json parts = json::array();
    for (const auto& part : LibraryParts()) parts.push_back(ToJson(part));

    json categories = json::array();
    for (const auto& category : LibraryCategories()) categories.push_back(category);

    return json{
        {"schema", kSchemaVersion},
        {"unitSystem", "SI"},
        {"sources", sources},
        {"categories", categories},
        {"parts", parts},
    };
}

json CompatibilityToJson(const Port& a, const Port& b, const CompatibilityResult& result) {
    json payload = ToJson(result);
    payload["schema"] = kSchemaVersion;
    payload["portA"] = json{{"id", a.id}, {"kind", ToString(a.kind)},
                            {"nominal", a.size.nominal}};
    payload["portB"] = json{{"id", b.id}, {"kind", ToString(b.kind)},
                            {"nominal", b.size.nominal}};
    return payload;
}

}  // namespace SZM::Mechanical::json_io
