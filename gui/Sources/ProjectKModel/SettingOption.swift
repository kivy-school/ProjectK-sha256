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
    /// `folder` or `text`: what its value is. `switch`: a part of Kivy
    /// that is in the build or not, `1` or `0`.
    public let kind: String
    /// The platforms it is for, as cibuildwheel calls them; none: all.
    public let platforms: [String]
    /// What the server has kept for it, or nothing.
    public let value: String
    /// What the empty field says: what a build takes without it.
    public let placeholder: String
    /// What is wrong with it as it is, in a word or two, or nothing.
    public let problem: String

    public var id: String { name }

    /// Whether it is a part of Kivy that is in the build or not.
    public var isSwitch: Bool { kind == "switch" }

    public init(
        name: String, title: String, kind: String = "text", platforms: [String] = [], value: String = "",
        placeholder: String = "", problem: String = ""
    ) {
        self.name = name
        self.title = title
        self.kind = kind
        self.platforms = platforms
        self.value = value
        self.placeholder = placeholder
        self.problem = problem
    }
}
