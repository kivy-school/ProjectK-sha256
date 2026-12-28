//
//  MergedFile.swift
//  ProjectK
//

/// One file of the patch the enabled patches are merged into.
public struct MergedFile: Decodable, Identifiable, Equatable, Sendable {
    /// The file of Kivy it changes, from the root of its source.
    public let path: String
    /// The patches that change it, in the order they are merged in.
    public let patches: [String]
    /// Whether they patch it, add it or take it out.
    public let change: FileChange

    public var id: String { path }

    public init(path: String, patches: [String], change: FileChange = .patched) {
        self.path = path
        self.patches = patches
        self.change = change
    }
}
