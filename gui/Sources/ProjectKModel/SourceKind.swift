//
//  SourceKind.swift
//  ProjectK
//

/// What the Kivy to build is named by.
public enum SourceKind: String, Codable, CaseIterable, Sendable {
    /// A release, from PyPI.
    case version
    /// A branch of Kivy's repository, like master.
    case branch
    /// A commit of Kivy's repository, by its id.
    case commit

    public var title: String {
        switch self {
        case .version: "Version"
        case .branch: "Branch"
        case .commit: "Commit"
        }
    }

    /// What its field shows while nothing is typed.
    public var prompt: String {
        switch self {
        case .version: "2.3.2"
        case .branch: "master"
        case .commit: "commit id"
        }
    }
}
