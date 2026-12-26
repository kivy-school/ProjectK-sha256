//
//  BuildProgress.swift
//  ProjectK
//

/// A build, and what it printed since it was last asked: `/api/builds/<n>`.
struct BuildProgress: Decodable {
    let build: Int
    let status: BuildStatus
    /// Why it failed, or nothing.
    let error: String
    /// What it was asked to build.
    let order: BuildOrder?
    /// The wheels it made, once it is done.
    let wheels: [String]
    let lines: [String]
    /// The number of lines it has printed up to here: what to ask after.
    let next: Int
}
