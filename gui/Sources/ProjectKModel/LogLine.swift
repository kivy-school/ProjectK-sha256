//
//  LogLine.swift
//  ProjectK
//

/// One line a build printed.
public struct LogLine: Identifiable, Equatable, Sendable {
    /// Its place in all the build has printed.
    public let id: Int
    public let text: String

    /// A line the build itself says where it is with, like `== patching`.
    public var isStep: Bool { text.hasPrefix("== ") }

    /// A command the build runs.
    public var isCommand: Bool { text.hasPrefix("$ ") }
}
