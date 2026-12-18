#include "Assembly/AssemblyGraph.hpp"
#include <iostream>
#include <memory>

int main() {
    auto root = std::make_shared<SZM::Entity>("root");
    SZM::Assembly::AssemblyGraphManager graph(root);
    const SZM::UUID missing{0x1111111111111111ULL, 0x2222222222222222ULL};
    bool threw = false;
    try {
        graph.InstantiateAsset(root, missing, SZM::Assembly::AssetType::Part, SZM::Transform{}, "missing-part");
    } catch (const std::exception& error) {
        threw = true;
        std::cout << "error=" << error.what() << '\n';
    }
    std::cout << "threw=" << threw << " root_children=" << root->GetChildren().size() << '\n';
    return root->GetChildren().empty() ? 0 : 1;
}
