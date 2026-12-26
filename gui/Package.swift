// swift-tools-version: 6.3

import PackageDescription

// The GUI of ProjectK: a NucleantUI app, built for WebAssembly and served by
// the `projectk` command as a page (tools/build_gui.py builds it).
let package = Package(
    name: "ProjectK",
    platforms: [.macOS(.v14), .iOS(.v17)],
    dependencies: [
        .package(url: "https://github.com/NucleantUI/NucleantUI.git", .upToNextMinor(from: "0.3.20")),
        // How the app reaches the page it runs in, to call the server's
        // routes: resolved everywhere, built for wasm alone.
        .package(url: "https://github.com/swiftwasm/JavaScriptKit.git", .upToNextMinor(from: "0.63.0")),
    ],
    targets: [
        // What the app works on and what it asks the server: no views, so it
        // is tested without a window.
        .target(
            name: "ProjectKModel",
            dependencies: [
                .product(name: "JavaScriptKit", package: "JavaScriptKit", condition: .when(platforms: [.wasi])),
            ]
        ),
        .executableTarget(
            name: "ProjectK",
            dependencies: [
                "ProjectKModel",
                .product(name: "NucleantUI", package: "NucleantUI"),
            ]
        ),
        .testTarget(
            name: "ProjectKModelTests",
            dependencies: ["ProjectKModel"]
        ),
    ]
)
