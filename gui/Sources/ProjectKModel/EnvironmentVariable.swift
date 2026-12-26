//
//  EnvironmentVariable.swift
//  ProjectK
//

/// A variable of the environment every build runs in.
public struct EnvironmentVariable: Codable, Equatable, Sendable {
    public let name: String
    public let value: String

    public init(name: String, value: String) {
        self.name = name
        self.value = value
    }
}
