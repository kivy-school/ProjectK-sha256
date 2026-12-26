//
//  KivySource.swift
//  ProjectK
//

/// Where the source of Kivy comes from: a release by its version, or the
/// repository at a branch or at a commit.
public struct KivySource: Codable, Equatable, Sendable {
    public let kind: SourceKind
    /// The version, the name of the branch or the id of the commit.
    public let value: String

    public init(kind: SourceKind, value: String) {
        self.kind = kind
        self.value = value
    }

    /// As it is said in a line: `Kivy 2.3.2`, `Kivy master`, `Kivy 5cddda69d0`.
    public var label: String {
        switch kind {
        case .version, .branch: "Kivy \(value)"
        // An id in full is forty digits.
        case .commit: "Kivy \(value.prefix(10))"
        }
    }
}
