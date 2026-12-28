//
//  PatchOrder.swift
//  ProjectK
//

/// What `/api/preview` is asked for: a Kivy, the patches enabled for it,
/// and the platforms to say the build of.
struct PatchOrder: Encodable, Equatable {
    let source: KivySource
    let patches: [String]
    let platforms: [String]
}
