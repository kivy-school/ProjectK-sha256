//
//  PatchOrder.swift
//  ProjectK
//

/// What `/api/preview` is asked for: a release and the patches for it.
struct PatchOrder: Encodable, Equatable {
    let kivy: String
    let patches: [String]
}
