//
//  PlatformBuild.swift
//  ProjectK
//

/// What a platform is built with as things are picked and set: what a build
/// of the picked Kivy starts from, what the enabled patches add to it, and
/// the settings. A part of `/api/preview`.
public struct PlatformBuild: Decodable, Identifiable, Equatable, Sendable {
    /// What cibuildwheel calls the platform.
    public let name: String
    public let title: String
    /// The variables of the environment its build runs in, like `USE_SDL2`.
    public let environment: [BuildSetting]
    /// What else cibuildwheel is told for it, like `before-all`.
    public let options: [BuildSetting]

    public var id: String { name }

    public init(name: String, title: String, environment: [BuildSetting] = [], options: [BuildSetting] = []) {
        self.name = name
        self.title = title
        self.environment = environment
        self.options = options
    }
}
