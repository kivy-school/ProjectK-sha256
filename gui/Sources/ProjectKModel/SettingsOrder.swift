//
//  SettingsOrder.swift
//  ProjectK
//

/// What to keep for every build: `/api/settings`.
public struct SettingsOrder: Encodable, Equatable, Sendable {
    /// The options that are set, by the variable each sets.
    public let values: [String: String]
    public let variables: [EnvironmentVariable]

    public init(values: [String: String], variables: [EnvironmentVariable]) {
        self.values = values
        self.variables = variables
    }
}
