//
//  VariableRow.swift
//  ProjectK
//

/// A variable of the environment as it is typed: a row of the settings,
/// which stays the same row while its name is changed.
public struct VariableRow: Identifiable, Equatable, Sendable {
    public let id: Int
    public var name: String
    public var value: String

    public init(id: Int, name: String = "", value: String = "") {
        self.id = id
        self.name = name
        self.value = value
    }
}
