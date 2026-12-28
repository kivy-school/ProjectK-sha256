//
//  SwitchState.swift
//  ProjectK
//

/// What a part of Kivy is set to for every build: in it, not in it, or not
/// set, which leaves it to the patches and to Kivy itself.
public enum SwitchState: String, CaseIterable, Sendable {
    case unset = ""
    case on = "1"
    case off = "0"

    public var title: String {
        switch self {
        case .unset: "Default"
        case .on: "On"
        case .off: "Off"
        }
    }
}
