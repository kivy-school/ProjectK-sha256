//
//  BuildSettingRow.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

@View
struct BuildSettingRow {
    let setting: BuildSetting

    var body: some View {
        Text("\(setting.key) = \(setting.value)")
            .font(Theme.mono)
            .foregroundStyle(.secondary)
            .lineLimit(1)
            .padding(.horizontal, 10)
            .padding(.vertical, 3)
    }
}
