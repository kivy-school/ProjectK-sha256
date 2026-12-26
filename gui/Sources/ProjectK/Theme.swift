//
//  Theme.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

enum Theme {
    static let accent = Color(hex: 0x3D7BF4)
    static let page = DynamicShapeStyle(light: Color(hex: 0xF4F5F8), dark: Color(hex: 0x17191E))
    static let card = DynamicShapeStyle(light: Color(hex: 0xFFFFFF), dark: Color(hex: 0x20232A))
    static let log = DynamicShapeStyle(light: Color(hex: 0x1B1E24), dark: Color(hex: 0x0F1114))
    static let logText = Color(hex: 0xC9D1D9)
    static let logStep = Color(hex: 0x7FB4FF)
    static let logCommand = Color(hex: 0xE3B341)
    static let good = Color(hex: 0x2DA44E)
    static let bad = Color(hex: 0xD1242F)

    static let pad = 20.0
    static let gap = 10.0
    static let corner = 8.0
    /// A row's padding at its sides.
    static let rowPad = 14.0
    /// What is under a group of patches is set in by its chevron: the
    /// chevron's width and the gap after it.
    static let chevron = 14.0
    static let chevronGap = 8.0
    static let indent = chevron + chevronGap
    /// The least a row is high: what a finger needs.
    static let row = 44.0

    static let heading = Font.system(size: 11, weight: .semibold)
    static let body = Font.system(size: 13)
    static let detail = Font.system(size: 11)
    static let mono = Font.system(size: 11.5, design: .monospaced)

    /// The colour a build's status is said in.
    static func color(of status: BuildStatus) -> Color {
        switch status {
        case .running: accent
        case .done: good
        case .failed: bad
        case .cancelled: .gray
        }
    }

    /// A build's status as a word.
    static func word(for status: BuildStatus) -> String {
        switch status {
        case .running: "Running"
        case .done: "Done"
        case .failed: "Failed"
        case .cancelled: "Cancelled"
        }
    }
}
