"""Current pitch-placement check. Compare material sections in the installed frame."""

from math import cos, sin, pi


def repaired():
    from cad_service.standard_parts import build_gear_pair
    from shapely import affinity
    from shapely.geometry import Polygon
    from shapely.ops import unary_union

    def section(body):
        if not body.is_volume:
            raise AssertionError("open gear")
        return unary_union(
            [Polygon(face[:, :2]) for face in body.triangles[body.face_normals[:, 2] > 0.99]]
        )

    def sweep(teeth):
        mesh, meta = build_gear_pair(2, 20, teeth, 20, 10, 0, 0, False, 0)
        first, second = sorted(mesh.split(), key=lambda part: part.center_mass[0])
        a, b = section(first), section(second)
        x, y = second.center_mass[:2]
        d = teeth + 20
        if max(abs(x - d), abs(y)) > 1e-8 or meta["clearance_verified"] is not False:
            raise AssertionError("placement or unsupported clearance claim")
        areas = []
        wrong = []
        for i in range(128):
            driver = affinity.rotate(a, 360 * i / (128 * 20), origin=(0, 0))
            wheel = affinity.rotate(b, -360 * i / (128 * teeth), origin=(x, y))
            areas.append(driver.intersection(wheel).area)
            if teeth == 60 and i % 2 == 0:
                shifted = affinity.translate(wheel, d * (cos(pi / teeth) - 1), d * sin(pi / teeth))
                wrong.append(driver.intersection(shifted).area)
        if wrong and max(wrong) <= 10:
            raise AssertionError("prior rotated-center fault escaped")
        if max(areas) > 1e-10:
            raise AssertionError("material overlap")
        return areas

    even = sweep(60)
    odd = sweep(59)
    return dict(
        installed_peak=max(even[::2]),
        fixed_center_peak=max(even),
        odd_peak=max(odd),
        refinement_delta=max(even) - max(even[::2]),
    )
