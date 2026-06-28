// swift-tools-version: 5.9
import PackageDescription

let package = Package(
    name: "CapacitorMeshlink",
    platforms: [.iOS(.v15)],
    products: [
        .library(
            name: "CapacitorMeshlink",
            targets: ["MeshLinkPlugin"])
    ],
    dependencies: [
        .package(url: "https://github.com/ionic-team/capacitor-swift-pm.git", from: "8.0.0"),
        .package(path: "../MeshLink")
    ],
    targets: [
        .target(
            name: "MeshLinkPlugin",
            dependencies: [
                .product(name: "Capacitor", package: "capacitor-swift-pm"),
                .product(name: "Cordova", package: "capacitor-swift-pm"),
                .product(name: "MeshLink", package: "MeshLink")
            ],
            path: "ios/Sources/MeshLinkPlugin"),
        .testTarget(
            name: "MeshLinkPluginTests",
            dependencies: ["MeshLinkPlugin"],
            path: "ios/Tests/MeshLinkPluginTests")
    ]
)