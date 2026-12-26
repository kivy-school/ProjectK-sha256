//
//  PlatformInfo.swift
//  ProjectK
//

/// A platform cibuildwheel builds wheels for.
public struct PlatformInfo: Decodable, Identifiable, Equatable, Sendable {
    /// What cibuildwheel calls it.
    public let name: String
    public let title: String
    /// Whether the machine the server runs on can build for it.
    public let available: Bool
    /// What a build for it needs installed, if anything.
    public let needs: String
    /// The Pythons cibuildwheel builds wheels of it for, like `cp313`.
    public let pythons: [String]
    /// Why a build for it cannot start as things are set, or nothing.
    public let problem: String

    public var id: String { name }

    public init(
        name: String, title: String, available: Bool, needs: String = "", pythons: [String] = [],
        problem: String = ""
    ) {
        self.name = name
        self.title = title
        self.available = available
        self.needs = needs
        self.pythons = pythons
        self.problem = problem
    }
}
