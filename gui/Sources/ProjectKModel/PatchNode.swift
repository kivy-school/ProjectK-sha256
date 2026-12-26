//
//  PatchNode.swift
//  ProjectK
//

/// One folder of the tree of patches, as the server lists it: a group, which
/// is a kind of patches and has what is under it, or a patch, which says
/// which Kivy it is for.
public struct PatchNode: Decodable, Identifiable, Equatable, Sendable {
    /// Its folder, from patch_set/: `kivy-vulkan/external-providers`.
    public let name: String
    public let title: String
    public let description: String
    /// A patch: the Kivy it is for, as written in its manifest. Whether
    /// that is the Kivy that is picked, the server says.
    public let kivy: String
    /// A group: what is under it, in the order it is merged in.
    public let children: [PatchNode]

    public var id: String { name }

    public var isGroup: Bool { !children.isEmpty }

    /// The patches of the subtree, itself if it is one, in the order they
    /// are merged in.
    public var patches: [PatchNode] {
        isGroup ? children.flatMap(\.patches) : [self]
    }

    public init(name: String, title: String, description: String = "", kivy: String = "", children: [PatchNode] = []) {
        self.name = name
        self.title = title
        self.description = description
        self.kivy = kivy
        self.children = children
    }
}
