//
//  PatchExport.swift
//  ProjectK
//

/// What `/api/export` wrote: the merged patch, in a folder of the project.
struct PatchExport: Decodable {
    /// Where it is.
    let folder: String
    /// How many files of Kivy it changes.
    let files: Int
}
