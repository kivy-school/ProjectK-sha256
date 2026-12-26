//
//  BuildSetting.swift
//  ProjectK
//

/// One value the enabled patches add to `[tool.cibuildwheel]` of the build.
public struct BuildSetting: Decodable, Identifiable, Equatable, Sendable {
    /// Where it is in the table, like `linux.environment.USE_X11`.
    public let key: String
    public let value: String

    public var id: String { key }

    public init(key: String, value: String) {
        self.key = key
        self.value = value
    }
}
