#include "Assembly/Mates.hpp"
#include <iostream>
#include <string>
using namespace SZM::Assembly;
int main() {
  RigidBodyState a(1, true), b(2, false);
  TwoPlateMatePorts ports;
  ports.MovingSeatingFace.LocalAxis = -Eigen::Vector3d::UnitZ();
  TwoPlateMateCommand command;
  std::string diagnostic;
  if (!CreateTwoPlateMateCommand(1, 2, ports, &a, &b, command, diagnostic)) return 1;
  if (!command.Ports.BaseSeatingFace.LocalReferenceAxis.isApprox(
        ports.BaseSeatingFace.LocalReferenceAxis)) return 4;
  ports.BaseClearanceHole.LocalReferenceAxis = Eigen::Vector3d::UnitZ();
  TwoPlateMateCommand rejected;
  if (CreateTwoPlateMateCommand(1, 2, ports, &a, &b, rejected, diagnostic)) return 2;
  std::cout << diagnostic << '\n';
  return diagnostic.find("E_MATE_PORT_REFERENCE") != std::string::npos ? 0 : 3;
}
