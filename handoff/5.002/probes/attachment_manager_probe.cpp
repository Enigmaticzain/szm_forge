#include "Assembly/AttachmentManager.hpp"
#include <cmath>
#include <limits>
#include <stdexcept>
#include <string>
#include <vector>
#include <iostream>
using namespace SZM::Assembly;
int main() {
  AttachmentManager manager;
  BoltSpec spec; spec.thread.nominalDiameter=8; spec.thread.pitch=1.25f; spec.length=22;
  SurfaceReference bad; bad.instanceId=1; bad.worldPosition={1,2,3}; bad.surfaceNormal={0,0,0};
  try { manager.PlaceBolt(1,bad,spec); return 2; } catch (const std::invalid_argument&) {}
  if (manager.GetBoltCount()!=0) return 3;
  SurfaceReference surface; surface.instanceId=1; surface.worldPosition={1,2,3}; surface.surfaceNormal={0,0,2}; surface.offset=2;
  auto id=manager.PlaceBolt(1,surface,spec);
  auto* bolt=manager.GetBolt(id);
  if (!bolt || std::abs(bolt->GetWorldPosition().z-5)>1e-9) return 4;
  BoltPattern pattern; pattern.type=PatternType::Custom;
  pattern.customPositions={{0,0,0},{std::numeric_limits<double>::quiet_NaN(),0,0}};
  try { manager.PlaceBoltPattern(1,surface,spec,pattern); return 5; } catch (const std::invalid_argument&) {}
  std::cout << "bolts=" << manager.GetBoltCount() << " worldZ=" << bolt->GetWorldPosition().z << "\n";
  return manager.GetBoltCount()==1 ? 0:6;
}
