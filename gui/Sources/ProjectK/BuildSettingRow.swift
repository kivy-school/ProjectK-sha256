//
//  BuildSettingRow.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

@View
struct BuildSettingRow {
    let setting: BuildSetting
    /// A variable of the environment of the build, not something
    /// cibuildwheel is told.
    let isVariable: Bool

    var body: some View {
        Text("\(setting.key) = \(setting.value)")
            .font(Theme.mono)
            .foregroundStyle(isVariable ? AnyShapeStyle(.primary) : AnyShapeStyle(.secondary))
            .lineLimit(1)
            .padding(.horizontal, 10)
            .padding(.vertical, 3)
    }
}
