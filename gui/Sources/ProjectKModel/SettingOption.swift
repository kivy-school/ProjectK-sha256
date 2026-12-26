//
//  SettingOption.swift
//  ProjectK
//

/// Something that can be set for every build: a variable of the
/// environment the build runs in, under a name of its own.
public struct SettingOption: Decodable, Identifiable, Equatable, Sendable {
    /// The variable it sets, like `ANDROID_HOME`.
    public let name: String
    public let title: String
    public let description: String
    /// `folder` or `text`: what its value is.
    public let kind: String
    /// The platforms it is for, as cibuildwheel calls them; none: all.
    public let platforms: [String]
    /// What the server has kept for it, or nothing.
    public let value: String
    /// What a build takes while nothing is set: what the machine has.
    public let found: String
    /// What a build takes when nothing is set or found, in words.
    public let fallback: String

    public var id: String { name }

    public init(
        name: String, title: String, description: String = "", kind: String = "text", platforms: [String] = [],
        value: String = "", found: String = "", fallback: String = ""
    ) {
        self.name = name
        self.title = title
        self.description = description
        self.kind = kind
        self.platforms = platforms
        self.value = value
        self.found = found
        self.fallback = fallback
    }
}
