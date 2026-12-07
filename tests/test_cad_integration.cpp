#include "CAD/CADIntegration.hpp"
#include <httplib.h>
#include <stdexcept>

static void require(bool condition) { if (!condition) throw std::runtime_error("CAD integration test failed"); }
#include <cmath>
#include <thread>

int main() {
    httplib::Server server;
    server.Post("/cad/import", [](const httplib::Request& req, httplib::Response& res) {
        require(req.body.find("file_path") != std::string::npos);
        if (req.body.find("bad.step") != std::string::npos) {
            res.set_content(R"({"mesh":{"units":"mm","vertices":[0,0,0,1,0,0,0,1,0],"normals":[0,0,1,0,0,1,0,0,1],"indices":[0,1,3]}})", "application/json");
        } else {
            res.set_content(R"({"mesh":{"units":"mm","vertices":[0,0,0,1000,0,0,0,1000,0],"normals":[0,0,1,0,0,1,0,0,1],"indices":[0,1,2]}})", "application/json");
        }
    });
    int port = server.bind_to_any_port("127.0.0.1");
    require(port > 0);
    std::thread thread([&] { server.listen_after_bind(); });
    SZM::CAD::CADMesh mesh;
    std::string error;
    require(SZM::CAD::CADIntegration::Import("ok.step", 0.1, mesh, error, port));
    require(mesh.vertices.size() == 3 && std::abs(mesh.vertices[1].x - 1.0) < 1e-9);
    require(!SZM::CAD::CADIntegration::Import("bad.step", 0.1, mesh, error, port));
    require(!error.empty() && mesh.vertices.size() == 3); // failed imports do not mutate output
    server.stop();
    thread.join();
}
