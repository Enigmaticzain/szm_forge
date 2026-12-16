#!/usr/bin/env python3
"""Independent analytic oracle for a centered through-hole in a rectangular plate.

Standard library only; no CAD kernel, product geometry, or measurement output is read.
Run: python3 -B handoff/1.013/hole_oracle.py
"""
from dataclasses import dataclass
from math import pi, isclose


@dataclass(frozen=True)
class HoleCase:
    width_mm: float
    height_mm: float
    thickness_mm: float
    diameter_mm: float
    center_x_mm: float
    center_y_mm: float
    suppressed: bool = False


def rectangle_center(width_mm: float, height_mm: float, origin_x_mm: float = 0.0,
                     origin_y_mm: float = 0.0) -> tuple[float, float]:
    """Center in the plate's XY frame; origin is its lower-left corner."""
    return origin_x_mm + width_mm / 2.0, origin_y_mm + height_mm / 2.0


def expected_volume_mm3(case: HoleCase) -> float:
    blank = case.width_mm * case.height_mm * case.thickness_mm
    if case.suppressed:
        return blank
    radius = case.diameter_mm / 2.0
    return blank - pi * radius * radius * case.thickness_mm


def position_matches(case: HoleCase, measured_xy_mm: tuple[float, float],
                     tolerance_mm: float = 1e-9) -> bool:
    """Check both coordinates independently against the recomputed XY center."""
    expected = rectangle_center(case.width_mm, case.height_mm)
    return all(isclose(actual, target, rel_tol=0.0, abs_tol=tolerance_mm)
               for actual, target in zip(measured_xy_mm, expected))


def check(case: HoleCase, measured_xy_mm: tuple[float, float],
          measured_volume_mm3: float, tolerance_mm3: float = 1e-9) -> tuple[bool, bool]:
    """Return separate (volume_ok, position_ok); neither criterion masks the other."""
    volume_ok = isclose(measured_volume_mm3, expected_volume_mm3(case),
                        rel_tol=0.0, abs_tol=tolerance_mm3)
    position_ok = case.suppressed or position_matches(case, measured_xy_mm)
    return volume_ok, position_ok


def main() -> None:
    first = HoleCase(100, 60, 6, 9, 50, 30)
    second = HoleCase(120, 60, 8, 9, 60, 30)
    off_center = HoleCase(100, 60, 6, 9, 51, 30)
    suppressed = HoleCase(100, 60, 6, 9, 50, 30, suppressed=True)

    # Positive controls, analytic center recomputation, and explicit suppression.
    assert rectangle_center(first.width_mm, first.height_mm) == (50.0, 30.0)
    assert rectangle_center(second.width_mm, second.height_mm) == (60.0, 30.0)
    assert check(first, (50, 30), expected_volume_mm3(first)) == (True, True)
    assert check(second, (60, 30), expected_volume_mm3(second)) == (True, True)
    assert check(suppressed, (50, 30), expected_volume_mm3(suppressed)) == (True, True)

    # Meaningful negative: the off-center bore has exactly the right removed volume,
    # so volume-only validation passes, but the independent position check must fail.
    assert expected_volume_mm3(off_center) == expected_volume_mm3(first)
    assert check(off_center, (51, 30), expected_volume_mm3(off_center)) == (True, False)

    for label, case in (("baseline", first), ("resized", second), ("suppressed", suppressed)):
        print(f"{label}: center_xy_mm={rectangle_center(case.width_mm, case.height_mm)} "
              f"volume_mm3={expected_volume_mm3(case):.12f}")
    print("off_center: volume_check=PASS position_check=FAIL (expected)")


if __name__ == "__main__":
    main()
