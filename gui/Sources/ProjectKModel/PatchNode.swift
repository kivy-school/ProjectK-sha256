//
//  PatchNode.swift
//  ProjectK
//

/// One folder of the tree of patches, as the server lists it: a group, which
/// is a kind of patches and has what is under it, or a patch, which says
/// which releases of Kivy it is for.
public struct PatchNode: Decodable, Identifiable, Equatable, Sendable {
    /// Its folder, from patch_set/: `kivy-vulkan/external-providers`.
    public let name: String
    public let title: String
    public let description: String
    /// A patch: the releases of Kivy it is for, as written in its manifest.
    public let kivy: String
    /// A patch: those of the releases on offer that it is for.
    public let versions: [String]
    /// A group: what is under it, in the order it is merged in.
    public let children: [PatchNode]

    public var id: String { name }

    public var isGroup: Bool { !children.isEmpty }

    /// The last part of its name: its own folder.
    public var folder: String {
        name.split(separator: "/").last.map(String.init) ?? name
    }

    /// The patches of the subtree, itself if it is one, in the order they
    /// are merged in.
    public var patches: [PatchNode] {
        isGroup ? children.flatMap(\.patches) : [self]
    }

    /// Whether it has anything for a release: a patch that is for it, or a
    /// group with such a patch under it.
    public func isFor(_ version: String) -> Bool {
        isGroup ? children.contains { $0.isFor(version) } : versions.contains(version)
    }

    public init(
        name: String, title: String, description: String = "", kivy: String = "", versions: [String] = [],
        children: [PatchNode] = []
    ) {
        self.name = name
        self.title = title
        self.description = description
        self.kivy = kivy
        self.versions = versions
        self.children = children
    }
}
