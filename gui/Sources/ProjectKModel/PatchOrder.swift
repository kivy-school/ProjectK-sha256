//
//  PatchOrder.swift
//  ProjectK
//

/// What `/api/preview` is asked for: a Kivy and the patches enabled for it.
struct PatchOrder: Encodable, Equatable {
    let source: KivySource
    let patches: [String]
}
