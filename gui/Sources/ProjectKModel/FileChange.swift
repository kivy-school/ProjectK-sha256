//
//  FileChange.swift
//  ProjectK
//

/// What the enabled patches do to a file of Kivy.
public enum FileChange: String, Decodable, Sendable {
    /// It is Kivy's file with the patches merged into it.
    case patched
    /// Kivy has no such file: it comes with a patch.
    case added
    /// It is taken out of Kivy.
    case removed

    /// What is said beside the file; nothing for one that is patched.
    public var word: String {
        self == .patched ? "" : rawValue
    }
}
