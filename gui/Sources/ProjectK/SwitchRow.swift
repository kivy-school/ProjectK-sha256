//
//  SwitchRow.swift
//  ProjectK
//

import NucleantUI
import ProjectKModel

/// One part of Kivy: its name, the variable that says whether it is in a
/// build, the platforms that have it, and whether it is in, out, or left to
/// the patches and to Kivy.
@View
struct SwitchRow {
    let workbench: Workbench
    let option: SettingOption

    var body: some View {
        let workbench = self.workbench
        let name = option.name
        let state = Binding(get: { workbench.switchState(name) }, set: { workbench.setSwitch(name, to: $0) })
        HStack(spacing: 8) {
            Text(option.title)
                .fixedSize()
            Text(option.name)
                .font(Theme.mono)
                .foregroundStyle(.tertiary)
                .lineLimit(1)
            Spacer(minLength: 8)
            Text(workbench.platformTitles(of: option))
                .font(Theme.detail)
                .foregroundStyle(.tertiary)
                .lineLimit(1)
                .fixedSize()
            Picker(selection: state) {
                ForEach(SwitchState.allCases, id: \.self) { state in
                    Text(state.title)
                        .fixedSize()
                        .tag(state)
                }
            }
            .pickerStyle(.segmented)
            .fixedSize()
        }
        .padding(.horizontal, Theme.rowPad)
        .padding(.vertical, 8)
        .frame(maxWidth: .infinity, minHeight: Theme.row, alignment: .leading)
    }
}
