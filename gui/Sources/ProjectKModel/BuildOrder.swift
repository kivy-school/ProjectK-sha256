//
//  BuildOrder.swift
//  ProjectK
//

/// What `/api/builds` is asked to build, and what a build says it was
/// asked for.
public struct BuildOrder: Codable, Equatable, Sendable {
    public let kivy: String
    /// In the order they are merged in.
    public let patches: [String]
    public let platforms: [String]
    public let pythons: [String]

    public init(kivy: String, patches: [String], platforms: [String], pythons: [String]) {
        self.kivy = kivy
        self.patches = patches
        self.platforms = platforms
        self.pythons = pythons
    }
}
