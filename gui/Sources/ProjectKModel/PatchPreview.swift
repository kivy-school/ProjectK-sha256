//
//  PatchPreview.swift
//  ProjectK
//

/// What a Kivy and the patches enabled for it come to, and what the chosen
/// platforms are built with: `/api/preview`.
struct PatchPreview: Decodable {
    /// The version of Kivy the source is: a branch and a commit have one
    /// too.
    let version: String
    /// The patches that are for it, by name.
    let offered: [String]
    /// The files of Kivy the enabled ones change, merged into one patch.
    let files: [MergedFile]
    /// What each of the asked platforms is built with.
    let platforms: [PlatformBuild]
}
