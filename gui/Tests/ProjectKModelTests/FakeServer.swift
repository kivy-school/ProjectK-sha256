import Foundation
@testable import ProjectKModel

/// A server that answers from what it was given, and keeps what it was asked.
actor FakeServer {
    /// The answers of a route, by its path: each is given once, the last
    /// one again and again.
    private var answers: [String: [ServerResponse]] = [:]
    private(set) var requests: [ServerRequest] = []

    func answer(_ path: String, status: Int = 200, _ body: String) {
        answers[path, default: []].append(ServerResponse(status: status, body: body))
    }

    func take(_ request: ServerRequest) throws -> ServerResponse {
        requests.append(request)
        // A build is asked for with `?after=`, which is no part of the route.
        let route = String(request.path.split(separator: "?")[0])
        guard var waiting = answers[route], let next = waiting.first else {
            // What the patches come to is answered from what was asked.
            if route == "/api/preview" {
                return previewAnswer(to: request)
            }
            throw ServerError.unreachable("no answer for \(route)")
        }
        if waiting.count > 1 {
            waiting.removeFirst()
            answers[route] = waiting
        }
        return next
    }

    func bodies(of path: String) -> [String] {
        requests.filter { $0.path == path }.compactMap(\.body)
    }

    nonisolated var server: Server {
        Server { request in try await self.take(request) }
    }
}

/// The Kivy a source is, and the patches of `stateJSON`'s tree that are for
/// it: what the server would find.
let kivies: [String: (version: String, offered: [String])] = [
    "version 3.0.0": ("3.0.0", ["kivy-vulkan/window/metal-layer", "mobile-support"]),
    "version 2.3.2": (
        "2.3.2", ["kivy-vulkan/external-providers", "kivy-vulkan/window/no-sdl", "mobile-support"]
    ),
    "branch master": ("3.0.0.dev0", ["mobile-support"]),
    "commit 5cddda69d0": ("3.0.0.dev0", ["mobile-support"]),
]

private struct AskedPreview: Decodable {
    struct Source: Decodable {
        let kind: String
        let value: String
    }

    let source: Source
    let patches: [String]
}

/// `/api/preview` as the server answers it: the version, the patches for
/// it, a file for each of the asked ones that is for it, and a refusal for
/// a source there is none of.
func previewAnswer(to request: ServerRequest) -> ServerResponse {
    guard let asked = try? JSONDecoder().decode(AskedPreview.self, from: Data((request.body ?? "").utf8)) else {
        return ServerResponse(status: 400, body: #"{"error": "the request is no JSON"}"#)
    }
    guard let kivy = kivies["\(asked.source.kind) \(asked.source.value)"] else {
        let error = asked.source.kind == "version"
            ? "PyPI has no Kivy \(asked.source.value)"
            : "kivy/kivy has no \(asked.source.kind) \(asked.source.value)"
        return ServerResponse(status: 400, body: #"{"error": "\#(error)"}"#)
    }
    let merged = asked.patches.filter(kivy.offered.contains)
    let files = merged.map { #"{"path": "kivy/\#($0.split(separator: "/").last ?? "").py", "patches": ["\#($0)"]}"# }
    let offered = kivy.offered.map { #""\#($0)""# }
    let settings = merged.contains("kivy-vulkan/window/no-sdl") ? #"{"key": "environment.USE_SDL2", "value": "0"}"# : ""
    return ServerResponse(status: 200, body: """
        {"version": "\(kivy.version)", "offered": [\(offered.joined(separator: ", "))],
         "files": [\(files.joined(separator: ", "))], "settings": [\(settings)]}
        """)
}

let stateJSON = """
{
  "project": "/work/app", "wheelhouse": "/work/app/wheelhouse", "error": "",
  "versions": ["3.0.0", "2.3.2", "2.3.1"], "oldest": "2.3.1", "repository": "kivy/kivy",
  "tree": [
    {"name": "kivy-vulkan", "title": "Kivy on Vulkan", "description": "", "kivy": "",
     "children": [
       {"name": "kivy-vulkan/external-providers", "title": "External providers", "description": "",
        "kivy": ">=2.3.1,<3.0", "children": []},
       {"name": "kivy-vulkan/window", "title": "Window", "description": "", "kivy": "",
        "children": [
          {"name": "kivy-vulkan/window/no-sdl", "title": "Build without SDL", "description": "",
           "kivy": ">=2.3.1,<3.0", "children": []},
          {"name": "kivy-vulkan/window/metal-layer", "title": "Metal layer", "description": "",
           "kivy": ">=3.0", "children": []}
        ]}
     ]},
    {"name": "mobile-support", "title": "Mobile", "description": "", "kivy": ">=2.3.1", "children": []}
  ],
  "platforms": [
    {"name": "macos", "title": "macOS", "available": true, "needs": "", "pythons": ["cp312", "cp313", "cp314"],
     "problem": ""},
    {"name": "ios", "title": "iOS", "available": true, "needs": "Xcode", "pythons": ["cp313", "cp314"],
     "problem": ""},
    {"name": "android", "title": "Android", "available": true, "needs": "the Android SDK",
     "pythons": ["cp313", "cp314"], "problem": "Android wheels need the Android SDK: set its folder in the settings"},
    {"name": "windows", "title": "Windows", "available": false, "needs": "", "pythons": ["cp312", "cp313"],
     "problem": ""}
  ],
  "pythons": ["cp312", "cp313", "cp314"],
  "hostPlatform": "macos", "hostPython": "cp313",
  "wheels": ["old.whl"], "build": null,
  "settings": \(settingsJSON(sdk: "", variables: [("USE_X", "1")]))
}
"""

/// `settings` of the state, with what is kept for the Android SDK and as
/// other variables.
func settingsJSON(sdk: String, found: String = "", variables: [(String, String)] = []) -> String {
    let rows = variables.map { #"{"name": "\#($0.0)", "value": "\#($0.1)"}"# }
    return """
        {"options": [
           {"name": "ANDROID_HOME", "title": "Android SDK", "description": "The folder of the Android SDK.",
            "kind": "folder", "platforms": ["android"], "value": "\(sdk)", "found": "\(found)", "fallback": ""},
           {"name": "ANDROID_API_LEVEL", "title": "Android API level", "description": "",
            "kind": "text", "platforms": ["android"], "value": "", "found": "", "fallback": "24"}],
         "variables": [\(rows.joined(separator: ", "))]}
        """
}

/// The state as the server answers a kept setting with: the Android SDK is
/// set, and nothing stands in the way of a build for Android any more.
func keptStateJSON(sdk: String, variables: [(String, String)]) -> String {
    stateJSON
        .replacingOccurrences(
            of: "Android wheels need the Android SDK: set its folder in the settings", with: "")
        .replacingOccurrences(
            of: settingsJSON(sdk: "", variables: [("USE_X", "1")]), with: settingsJSON(sdk: sdk, variables: variables))
}
