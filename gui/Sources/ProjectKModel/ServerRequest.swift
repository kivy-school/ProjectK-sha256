//
//  ServerRequest.swift
//  ProjectK
//

/// One call of a route of the server `projectk` runs.
public struct ServerRequest: Equatable, Sendable {
    public var method: String
    /// From the root of the server, like `/api/state`.
    public var path: String
    /// JSON, for a POST.
    public var body: String?

    public init(method: String = "GET", path: String, body: String? = nil) {
        self.method = method
        self.path = path
        self.body = body
    }
}
