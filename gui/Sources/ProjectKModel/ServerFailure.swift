//
//  ServerFailure.swift
//  ProjectK
//

/// What a route answers when it refuses.
struct ServerFailure: Decodable {
    let error: String
}
