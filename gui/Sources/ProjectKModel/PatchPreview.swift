//
//  PatchPreview.swift
//  ProjectK
//

/// The enabled patches as one patch: `/api/preview`.
struct PatchPreview: Decodable {
    /// The files of Kivy it changes.
    let files: [MergedFile]
    /// What it adds to how Kivy is built.
    let settings: [BuildSetting]
}
