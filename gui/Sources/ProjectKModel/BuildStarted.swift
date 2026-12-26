//
//  BuildStarted.swift
//  ProjectK
//

/// The number of a build the server started, or was told to cancel.
struct BuildStarted: Decodable {
    let build: Int
}
