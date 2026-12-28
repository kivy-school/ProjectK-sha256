//
//  ExportOrder.swift
//  ProjectK
//

/// What `/api/export` is asked to write into the project: a Kivy and the
/// patches enabled for it, as the one patch they are merged into.
struct ExportOrder: Encodable, Equatable {
    let source: KivySource
    /// In the order they are merged in.
    let patches: [String]
}
