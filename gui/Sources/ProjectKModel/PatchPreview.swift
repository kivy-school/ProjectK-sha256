//
//  PatchPreview.swift
//  ProjectK
//

/// What a Kivy and the patches enabled for it come to: `/api/preview`.
struct PatchPreview: Decodable {
    /// The version of Kivy the source is: a branch and a commit have one
    /// too.
    let version: String
    /// The patches that are for it, by name.
    let offered: [String]
    /// The files of Kivy the enabled ones change, merged into one patch.
    let files: [MergedFile]
    /// What they add to how Kivy is built.
    let settings: [BuildSetting]
}
