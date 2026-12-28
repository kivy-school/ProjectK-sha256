//
//  BuildSetting.swift
//  ProjectK
//

/// One value a platform is built with: a variable of the environment of its
/// build, or something else cibuildwheel is told for it.
public struct BuildSetting: Decodable, Identifiable, Equatable, Sendable {
    /// Its name, like `USE_SDL2` or `before-all`.
    public let key: String
    public let value: String

    public var id: String { key }

    public init(key: String, value: String) {
        self.key = key
        self.value = value
    }
}
