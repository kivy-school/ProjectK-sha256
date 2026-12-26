//
//  Page.swift
//  ProjectK
//

/// A page beside the side bar: a tab of the main area.
public enum Page: Hashable, Sendable {
    /// The tree of patches to enable for the picked Kivy.
    case patches
    /// What is set for every build, like where the Android SDK is.
    case settings
}
