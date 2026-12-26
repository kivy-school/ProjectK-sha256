//
//  ServerResponse.swift
//  ProjectK
//

/// What a route answered.
public struct ServerResponse: Equatable, Sendable {
    /// The HTTP status.
    public var status: Int
    /// JSON.
    public var body: String

    public init(status: Int, body: String) {
        self.status = status
        self.body = body
    }
}
