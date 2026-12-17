#include "Assembly/Mates.hpp"
#include "Assembly/KinematicSolver.hpp"
#include <cmath>
#include <iostream>
#include <memory>
#include <string>
using namespace SZM::Assembly;
int main() {
  auto base = std::make_shared<RigidBodyState>(101, true);
  auto moving = std::make_shared<RigidBodyState>(102, false);
  base->Transform = Eigen::Isometry3d::Identity();
  moving->Transform = Eigen::Isometry3d::Identity();
  moving->Transform.translation() = Eigen::Vector3d(0.01, -0.02, 0.01);
  TwoPlateMatePorts ports;
  ports.BaseSeatingFace.LocalOriginMeters = Eigen::Vector3d(0,0,0.006);
  ports.BaseSeatingFace.LocalAxis = Eigen::Vector3d::UnitZ();
  ports.MovingSeatingFace.LocalOriginMeters = Eigen::Vector3d::Zero();
  ports.MovingSeatingFace.LocalAxis = -Eigen::Vector3d::UnitZ();
  ports.BaseClearanceHole.LocalOriginMeters = Eigen::Vector3d(0,0,0.006);
  ports.BaseClearanceHole.LocalAxis = Eigen::Vector3d::UnitZ();
  ports.MovingClearanceHole.LocalOriginMeters = Eigen::Vector3d::Zero();
  ports.MovingClearanceHole.LocalAxis = Eigen::Vector3d::UnitZ();
  TwoPlateMateCommand command;
  std::string diagnostic;
  if (!CreateTwoPlateMateCommand(101,102,ports,base.get(),moving.get(),command,diagnostic)) {
    std::cerr << diagnostic << "\n"; return 2;
  }
  KinematicSolver solver;
  solver.AddBody(base); solver.AddBody(moving); solver.AddMate(command.Mate);
  const bool solved=solver.Solve(80,1e-8);
  Eigen::VectorXd residual=Eigen::VectorXd::Zero(5);
  command.Mate->EvaluateResidual(residual,0);
  std::cout << "solved=" << solved << " dof=" << solver.GetSystemDOF()
            << " residual=" << residual.norm() << " translation="
            << moving->Transform.translation().transpose() << "\n";
  return solved && solver.GetSystemDOF()==1 && residual.norm()<1e-5 ? 0:1;
}
