//
//  BuildStatus.swift
//  ProjectK
//

/// How far a build has got.
public enum BuildStatus: String, Decodable, Sendable {
    case running
    case done
    case failed
    case cancelled
}
