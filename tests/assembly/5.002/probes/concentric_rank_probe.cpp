#include "Assembly/Mates.hpp"
#include <iostream>
using namespace SZM::Assembly;
int main(){RigidBodyState a(1,true),b(2,false);ConcentricMate m(1,2,Eigen::Vector3d::Zero(),Eigen::Vector3d::UnitZ(),Eigen::Vector3d::Zero(),Eigen::Vector3d::UnitZ(),&a,&b);Eigen::MatrixXd J=Eigen::MatrixXd::Zero(4,6);m.FillJacobian(J,0,-1,0);Eigen::JacobiSVD<Eigen::MatrixXd> s(J);std::cout<<"rank="<<s.rank()<<" sv="<<s.singularValues().transpose()<<"\n";return s.rank()==4?0:1;}
