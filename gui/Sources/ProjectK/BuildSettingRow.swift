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
        HStack(spacing: Theme.gap) {
            Text("\(setting.key) = \(setting.value)")
                .font(Theme.mono)
                .lineLimit(1)
            Spacer()
            Text("cibuildwheel")
                .font(Theme.detail)
                .foregroundStyle(.secondary)
        }
        .padding(.horizontal, Theme.rowPad)
        .padding(.vertical, 5)
    }
}
