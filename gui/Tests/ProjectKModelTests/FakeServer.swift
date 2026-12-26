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

let stateJSON = """
{
  "project": "/work/app", "wheelhouse": "/work/app/wheelhouse", "error": "",
  "versions": ["3.0.0", "2.3.2", "2.3.1"],
  "tree": [
    {"name": "kivy-vulkan", "title": "Kivy on Vulkan", "description": "", "kivy": "", "versions": [],
     "children": [
       {"name": "kivy-vulkan/external-providers", "title": "External providers", "description": "",
        "kivy": "<3.0,>=2.3.1", "versions": ["2.3.2", "2.3.1"], "children": []},
       {"name": "kivy-vulkan/window", "title": "Window", "description": "", "kivy": "", "versions": [],
        "children": [
          {"name": "kivy-vulkan/window/no-sdl", "title": "Build without SDL", "description": "",
           "kivy": "<3.0,>=2.3.1", "versions": ["2.3.2", "2.3.1"], "children": []},
          {"name": "kivy-vulkan/window/metal-layer", "title": "Metal layer", "description": "",
           "kivy": ">=3.0", "versions": ["3.0.0"], "children": []}
        ]}
     ]},
    {"name": "mobile-support", "title": "Mobile", "description": "", "kivy": ">=2.3.1",
     "versions": ["3.0.0", "2.3.2", "2.3.1"], "children": []}
  ],
  "platforms": [
    {"name": "macos", "title": "macOS", "available": true, "needs": "", "pythons": ["cp312", "cp313", "cp314"]},
    {"name": "ios", "title": "iOS", "available": true, "needs": "Xcode", "pythons": ["cp313", "cp314"]},
    {"name": "windows", "title": "Windows", "available": false, "needs": "", "pythons": ["cp312", "cp313"]}
  ],
  "pythons": ["cp312", "cp313", "cp314"],
  "hostPlatform": "macos", "hostPython": "cp313",
  "wheels": ["old.whl"], "build": null
}
"""
