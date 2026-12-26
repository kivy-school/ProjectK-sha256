//
//  SettingsState.swift
//  ProjectK
//

/// What is set for every build, as the server keeps it for the project.
public struct SettingsState: Decodable, Equatable, Sendable {
    /// What can be set under a name of its own.
    public let options: [SettingOption]
    /// Any other variable of the environment.
    public let variables: [EnvironmentVariable]

    public init(options: [SettingOption] = [], variables: [EnvironmentVariable] = []) {
        self.options = options
        self.variables = variables
    }
}
